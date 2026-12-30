//! A store of compiled units, common to all the projects of the machine.
//!
//! What comes from a registry or a Git repository at a given revision never changes: once it has been compiled, there is no
//! need to do it again for another project, another worktree or an empty `target` directory. So the units whose package and all
//! of whose dependencies are in that case are built directly in `$CARGO_HOME/magasin`, whatever they are: libraries, procedural
//! macros, build scripts, and also what running these gives. Nothing is copied: the paths that end up in the files are the same
//! for everyone.
//!
//! `CARGO_MAGASIN=0` disables it, and an absolute path puts it somewhere else.
//!
//! # Places
//!
//! ```text
//! magasin/v1/
//!     .lock                      # shared by all the running Cargos, exclusive to clean up
//!     <package>/
//!         <key>-<n>/             # a place: one result
//!             .lock              # exclusive for the one that builds it
//!             entry.json         # written last: the unit is complete, and won't change any more
//!             contexts           # for build scripts, see below
//!             vars               # for procedural macros, see below
//!             out/ fingerprint/ run/ target/
//!         <key>.excluded         # not for the store
//! ```
//!
//! The *key* is made of everything that Cargo knows beforehand, see [`key`]: the command, the place of each dependency, the
//! compiler. The rest is only known afterwards: the environment variables that the code has read and the files that a build
//! script depends on. If they are different in another project, it gets another place with the same key and the next number.
//! They don't disturb each other: a complete unit is never modified, only deleted as a whole by [`cleanup`], when no Cargo is
//! running.
//!
//! A unit is only as good as the dependencies that it was built with. If one of them disappears and is built again, that can
//! give something else (some procedural macros aren't deterministic), so each time has its *nonce*, and an entry contains
//! those of the dependencies.
//!
//! # Build scripts
//!
//! They can look at anything without saying it. So the *context* is taken into account too: nearly all the environment, and when
//! what is installed on the system has last changed, see [`Surroundings`]. When a script has never been run in this context, it's
//! run again on the side. If it gives the same thing, which is what nearly always happens, then this context is written down,
//! and nothing else has to be built. If it doesn't, that's another place.
//!
//! rustc says which variables `env!` reads, but not what procedural macros do. If the name of a variable that isn't usual is
//! somewhere in a macro, its value is part of the key of all that can use this macro.
//!
//! A project that has already used a place keeps it as long as what the script *declares* is the same, as without the store.
//!
//! # Copies in the project
//!
//! A project can have its own version of a package in its directory, with `[patch]`. Without anything special, all those of the
//! registry that depend on it would be built in each project. So it's treated in the same way as they are, from a
//! [copy of its sources](Snapshot) in the store, until the first time that it's modified: whoever works on it is better off
//! with the incremental compilation, and without keeping every version.
//!
//! # When in doubt
//!
//! The unit is built in the project, as if there was no store, as well as all those that depend on it. There can be doubts
//! before, see [`is_eligible`], but also after: a build script that fails, that writes out of its directory or that wants one of
//! the variables that are hidden from it. What had been planned then doesn't hold any more: the job returns [`Replan`], and
//! everything starts again from the beginning, with what has already been built and an [exclusion](Exclusion).

mod cleanup;
mod entry;
mod key;
mod sources;
mod surroundings;

use std::cell::RefCell;
use std::fmt;
use std::fs::{self, OpenOptions};
use std::path::{Path, PathBuf};
use std::sync::{Arc, Mutex, OnceLock};
use std::time::{Duration, SystemTime};

use anyhow::Context as _;
use cargo_util::paths;
use tracing::{debug, info};

use self::entry::{Declared, Entry};
use self::sources::Snapshot;
use self::surroundings::{Surroundings, append};
use super::custom_build::{self, BuildOutput};
use super::fingerprint::{self, DirtyReason, parse_dep_info};
use super::job_queue::{Job, JobState, Work};
use super::{BuildRunner, CompileMode, CrateType, Executor, FileFlavor, Unit};
use crate::util::data_structures::{HashMap, HashSet};
use crate::util::flock::{self, is_on_nfs_mount};
use crate::util::{CargoResult, FileLock, Filesystem};
use crate::workspace::{PackageId, SourceId, TargetKind};
use crate::workspace::manifest::ManifestMetadata;

/// Where the store of this process is, once it is open.
static ROOT: OnceLock<PathBuf> = OnceLock::new();

/// How many times to start again before giving up on the store.
const MAX_ROUNDS: usize = 50;
/// How many results there can be for the same key.
const MAX_PLACES: usize = 100;

/// The units to build in the store, and where.
pub struct Magasin {
    root: PathBuf,
    places: HashMap<Unit, Arc<Place>>,
    surroundings: Arc<Surroundings>,
    attempts: Arc<Attempts>,
    /// The directories where the project is built.
    project_dirs: Vec<PathBuf>,
    /// The places that this project has used last time, for its build scripts.
    habits: RefCell<Habits>,
    /// Keys of the units that would have been here if it weren't for an [`Exclusion`].
    excluded: Vec<String>,
    /// The packages in the directory of the project, with the key of the habit that goes with each of them.
    snapshots: HashMap<PackageId, Option<(String, Arc<Snapshot>)>>,
    /// So that nobody cleans up.
    lock: FileLock,
}

/// Where a unit is, or will be.
pub struct Place {
    /// What identifies it among the units of the same package.
    pub name: String,
    key: String,
    dir: PathBuf,
    /// The outputs of rustc, or `$OUT_DIR` for a build script that runs.
    out_dir: PathBuf,
    state: State,
    deps: Vec<Arc<Place>>,
    /// Known once someone begins to build it.
    nonce: OnceLock<String>,
    /// The environment variables that the procedural macros which can be reached from there may read.
    vars: Vec<String>,
    /// The sources, if they come from the project.
    snapshot: Option<Arc<Snapshot>>,
}

enum State {
    /// Complete.
    Ready,
    /// To build, unless someone else does it first.
    Missing,
    /// The build script has never been run in this context.
    Unverified {
        /// Where to run it again.
        side: PathBuf,
        /// The other results that it has given.
        others: Vec<PathBuf>,
    },
}

impl Place {
    pub fn out_dir(&self) -> &Path {
        &self.out_dir
    }

    pub fn fingerprint_dir(&self) -> PathBuf {
        self.dir.join("fingerprint")
    }

    pub fn run_dir(&self) -> PathBuf {
        self.dir.join("run")
    }

    /// Makes a command that was prepared for the project work on the copy of the sources, if there is one.
    pub fn relocate(&self, cmd: &mut cargo_util::ProcessBuilder) {
        if let Some(snapshot) = &self.snapshot {
            snapshot.relocate(cmd);
        }
    }

    /// Whether what rustc says has to wait until the result is known to be useful.
    pub fn is_quiet(&self) -> bool {
        self.snapshot.is_some()
    }

    /// Whether the files are there already.
    pub fn is_built(&self) -> bool {
        !matches!(self.state, State::Missing)
    }
}

/// What a job returns when the plan has to be made again.
#[derive(Debug)]
pub struct Replan;

impl fmt::Display for Replan {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str("the plan of the build has to be made again")
    }
}

impl std::error::Error for Replan {}

/// What is remembered from an attempt to the next one.
#[derive(Default)]
pub struct Attempts {
    rounds: Mutex<usize>,
    /// Keys of the units that aren't for the store after all.
    excluded: Mutex<HashSet<String>>,
    /// The packages whose compilation has already been announced to the user.
    announced: Mutex<HashSet<PackageId>>,
}

/// Why a unit can't be in the store.
#[derive(Copy, Clone, Debug)]
enum Exclusion {
    /// Forever.
    Unsuitable,
    /// In this context, and for some time.
    Failed,
}

/// Whether this path is in the store.
pub fn contains(path: &Path) -> bool {
    ROOT.get().is_some_and(|root| path.starts_with(root))
}

/// Where to put the store, if there is to be one.
fn root(build_runner: &BuildRunner<'_, '_>) -> Option<PathBuf> {
    let bcx = build_runner.bcx;
    let gctx = bcx.gctx;
    let unstable = gctx.cli_unstable();
    let root = match gctx.get_env("CARGO_MAGASIN").ok() {
        Some(path) if Path::new(path).is_absolute() => PathBuf::from(path),
        Some("1") => gctx.home().as_path_unlocked().join("magasin"),
        Some(_) => return None,
        // The test suite of Cargo says where each file is expected.
        None if gctx.get_env("__CARGO_TEST_ROOT").is_ok()
            && gctx.get_env("__CARGO_TEST_MAGASIN").is_err() =>
        {
            return None;
        }
        None => gctx.home().as_path_unlocked().join("magasin"),
    };
    let is_usual = cfg!(target_os = "linux")
        && unstable.build_dir_new_layout
        && unstable.build_std.is_none()
        && !unstable.checksum_freshness
        && !unstable.section_timings
        && !unstable.binary_dep_depinfo
        && !bcx.build_config.sbom
        // `cargo fix`
        && bcx.build_config.rustfix_diagnostic_server.borrow().is_none();
    is_usual.then(|| root.join("v1"))
}

impl Magasin {
    /// Decides what to build in the store. To be called when the layout of the project is known, and before anything is created.
    #[tracing::instrument(skip_all)]
    pub fn plan(
        build_runner: &BuildRunner<'_, '_>,
        attempts: &Arc<Attempts>,
    ) -> CargoResult<Option<Magasin>> {
        let Some(root) = root(build_runner) else {
            return Ok(None);
        };
        // Nothing is created for the projects that have no use for it.
        let ws = build_runner.bcx.ws;
        let is_member = |unit: &Unit| ws.is_member(&unit.pkg);
        if build_runner.bcx.unit_graph.keys().all(is_member) {
            return Ok(None);
        }
        {
            let mut rounds = attempts.rounds.lock().unwrap();
            *rounds += 1;
            if *rounds > MAX_ROUNDS {
                build_runner.bcx.gctx.shell().warn(
                    "the store of dependencies doesn't settle down, it won't be used this time",
                )?;
                return Ok(None);
            }
        }
        let open = || -> CargoResult<FileLock> {
            // Without the `CACHEDIR.TAG` of the other directories of Cargo: some build scripts look for it above `$OUT_DIR`, to
            // write next to it. They would all do it in the same place.
            paths::create_dir_all(&root)?;
            anyhow::ensure!(!is_on_nfs_mount(&root), "no reliable locks there");
            Filesystem::new(root.clone()).open_ro_shared_create(
                entry::LOCK,
                build_runner.bcx.gctx,
                "the store of dependencies",
            )
        };
        let lock = match open() {
            Ok(lock) => lock,
            Err(error) => {
                debug!("no store: {error:?}");
                return Ok(None);
            }
        };
        if ROOT.get_or_init(|| root.clone()) != &root {
            return Ok(None);
        }

        let project_dirs = vec![
            ws.target_dir().into_path_unlocked(),
            ws.build_dir().into_path_unlocked(),
        ];
        let mut magasin = Magasin {
            places: HashMap::default(),
            surroundings: Arc::new(Surroundings::new(build_runner.bcx.gctx, &project_dirs)?),
            attempts: Arc::clone(attempts),
            habits: RefCell::new(Habits::load(build_runner.files().host_build_root())),
            excluded: Vec::new(),
            snapshots: HashMap::default(),
            project_dirs,
            root,
            lock,
        };
        let sources = [
            build_runner.bcx.gctx.registry_source_path(),
            build_runner.bcx.gctx.git_checkouts_path(),
        ]
        .map(|path| path.into_path_unlocked());
        let mut planner = Planner {
            build_runner,
            magasin: &mut magasin,
            toolchain: key::toolchain(build_runner)?,
            sources: &sources,
            patches: ws
                .root_patch()?
                .values()
                .flatten()
                .map(|patch| patch.dep.source_id())
                .collect(),
            refused: HashSet::default(),
        };
        for unit in &build_runner.bcx.roots {
            planner.place(unit)?;
        }
        Ok(Some(magasin))
    }

    /// The packages whose compilation has been announced before the plan was made again.
    pub fn announced(&self) -> HashSet<PackageId> {
        self.attempts.announced.lock().unwrap().clone()
    }

    pub fn set_announced(&self, packages: HashSet<PackageId>) {
        *self.attempts.announced.lock().unwrap() = packages;
    }

    pub fn places(&self) -> &HashMap<Unit, Arc<Place>> {
        &self.places
    }

    /// Hides from a build script of the store what isn't in its context.
    pub fn seal(&self, cmd: &mut cargo_util::ProcessBuilder) {
        self.surroundings.seal(cmd, &self.project_dirs);
    }

    /// To be called at the end of a successful build.
    pub fn finish(self) {
        let mut habits = self.habits.into_inner();
        for (unit, place) in &self.places {
            if unit.mode.is_run_custom_build()
                && let Some(nonce) = place.nonce.get()
            {
                habits.set(&place.key, &place.name, nonce);
            }
        }
        for key in &self.excluded {
            habits.set(key, Habits::EXCLUDED, Habits::EXCLUDED);
        }
        for (key, snapshot) in self.snapshots.values().flatten() {
            habits.set(key, &snapshot.hash, Habits::EXCLUDED);
        }
        habits.save();
        drop(self.lock);
        cleanup::run_sometimes(&self.root);
    }
}

struct Planner<'a, 'b, 'gctx> {
    build_runner: &'a BuildRunner<'b, 'gctx>,
    magasin: &'a mut Magasin,
    toolchain: String,
    /// The directories where the sources never change.
    sources: &'a [PathBuf],
    /// The packages that the project uses instead of those of the registry.
    patches: HashSet<SourceId>,
    refused: HashSet<Unit>,
}

impl Planner<'_, '_, '_> {
    /// Finds a place for a unit, after its dependencies. `None` if it isn't for the store.
    fn place(&mut self, unit: &Unit) -> CargoResult<Option<Arc<Place>>> {
        if let Some(place) = self.magasin.places.get(unit) {
            return Ok(Some(Arc::clone(place)));
        }
        if self.refused.contains(unit) {
            return Ok(None);
        }
        let mut deps = Vec::new();
        let mut suitable = self.is_eligible(unit);
        // Even if it isn't suitable, its dependencies can be.
        for dep in self.build_runner.unit_deps(unit) {
            match self.place(&dep.unit)? {
                Some(place) => deps.push(place),
                None => suitable = false,
            }
        }
        let mut place = None;
        if suitable && let Some(snapshot) = self.find_sources(unit) {
            // Whatever goes wrong here, it can still be built in the project.
            place = self.find_place(unit, deps, snapshot).unwrap_or_else(|error| {
                debug!("no place for {}: {error:?}", unit.pkg);
                None
            });
        }
        match &place {
            Some(place) => _ = self.magasin.places.insert(unit.clone(), Arc::clone(place)),
            None => _ = self.refused.insert(unit.clone()),
        }
        Ok(place)
    }

    /// Decides whether the sources of the unit can be trusted, and where they are if it's not where Cargo thinks.
    fn find_sources(&mut self, unit: &Unit) -> Option<Option<Arc<Snapshot>>> {
        let source = unit.pkg.package_id().source_id();
        let ws = self.build_runner.bcx.ws;
        if source.is_registry() || source.is_git() {
            // Not the package of a project which has its own copy of the registry.
            let never_changes = self.sources.iter().any(|dir| unit.pkg.root().starts_with(dir));
            return (never_changes && !unit.profile.incremental).then_some(None);
        }
        // The other packages of the project are those that are being developed. Building them from a copy would lose the
        // incremental compilation, and the breakpoints.
        if !source.is_path()
            || !self.patches.contains(&source)
            || ws.gctx().cli_unstable().root_dir.is_some()
            || !unit.target.src_path().path()?.starts_with(unit.pkg.root())
        {
            return None;
        }
        let id = unit.pkg.package_id();
        if !self.magasin.snapshots.contains_key(&id) {
            let snapshot = self.take_snapshot(unit);
            self.magasin.snapshots.insert(id, snapshot);
        }
        let snapshot = self.magasin.snapshots[&id].as_ref();
        snapshot.map(|(_, snapshot)| Some(Arc::clone(snapshot)))
    }

    /// Copies the sources of a package that is in the directory of the project, if it isn't being modified.
    fn take_snapshot(&mut self, unit: &Unit) -> Option<(String, Arc<Snapshot>)> {
        let ws_root = self.build_runner.bcx.ws.root();
        let relative = unit.pkg.root().strip_prefix(ws_root).ok()?;
        let key = key::KeyHasher::new("habit").os(relative.as_os_str()).finish();
        let habit = self.magasin.habits.borrow().get(&key).map(|(hash, _)| hash.to_string());
        let is_known = |hash: &str| habit.as_ref().is_none_or(|habit| habit == hash);
        let mut is_modified = habit.as_deref() == Some(Habits::EXCLUDED);
        let snapshot = if is_modified {
            None
        } else {
            let is_wanted = |hash: &str| {
                is_modified = !is_known(hash);
                !is_modified
            };
            Snapshot::take(&self.magasin.root, ws_root, &unit.pkg, is_wanted).unwrap_or_else(|error| {
                debug!("no copy of {}: {error:?}", unit.pkg);
                None
            })
        };
        if is_modified {
            debug!("{} is being modified", unit.pkg);
            self.magasin.excluded.push(key);
            return None;
        }
        Some((key, Arc::new(snapshot?)))
    }

    /// Whether there is nothing special about the unit.
    fn is_eligible(&self, unit: &Unit) -> bool {
        let build_runner = self.build_runner;
        let manifest = unit.pkg.manifest();
        let is_known_mode = matches!(
            unit.mode,
            CompileMode::Build | CompileMode::Check { test: false } | CompileMode::RunCustomBuild
        );
        // A dynamic library is copied next to the program.
        let is_known_kind = match unit.target.kind() {
            TargetKind::Lib(kinds) => kinds.iter().all(|kind| {
                matches!(
                    kind,
                    CrateType::Lib
                        | CrateType::Rlib
                        | CrateType::Cdylib
                        | CrateType::Staticlib
                        | CrateType::ProcMacro
                )
            }),
            TargetKind::CustomBuild => true,
            _ => false,
        };
        let is_overridden = unit.mode.is_run_custom_build()
            && manifest
                .links()
                .is_some_and(|links| unit.links_overrides.contains_key(links));
        // Cargo says that there is something wrong with that each time it compiles it.
        let has_useless_dep = {
            let deps = build_runner.unit_deps(unit);
            !deps.iter().any(|dep| dep.unit.target.is_linkable())
                && deps.iter().any(|dep| dep.unit.target.is_lib())
        };
        is_known_mode
            && is_known_kind
            && !is_overridden
            && !has_useless_dep
            && !build_runner.bcx.ws.is_member(&unit.pkg)
            && !build_runner.bcx.roots.contains(unit)
            && !build_runner.is_primary_package(unit)
            && !unit.artifact.is_true()
            && unit.artifact_target_for_features.is_none()
            && !unit.is_std
            && !unit.skip_non_compile_time_dep
            && unit.profile.trim_paths.is_none()
            && manifest.metabuild().is_none()
            && !manifest.is_embedded()
            && !custom_build::has_multiple_scripts(unit)
    }

    /// Looks for a result that suits this project, or decides where to put it.
    fn find_place(
        &mut self,
        unit: &Unit,
        deps: Vec<Arc<Place>>,
        snapshot: Option<Arc<Snapshot>>,
    ) -> CargoResult<Option<Arc<Place>>> {
        let magasin = &*self.magasin;
        let surroundings = &magasin.surroundings;
        let runs_script = unit.mode.is_run_custom_build();
        let mut vars: Vec<String> = Vec::new();
        for (dep, place) in self.build_runner.unit_deps(unit).iter().zip(&deps) {
            if !dep.unit.mode.is_run_custom_build() {
                vars.extend(place.vars.iter().cloned());
            }
        }
        vars.sort();
        vars.dedup();
        let key = key::unit_key(
            self.build_runner,
            unit,
            &self.toolchain,
            surroundings,
            &deps,
            &vars,
            snapshot.as_deref(),
        )?;
        let package = unit.pkg.package_id();
        let parent = magasin
            .root
            .join(format!("{}-{}", package.name(), package.version()));
        let habits = magasin.habits.borrow();
        let habit = habits.get(&key);
        if magasin.attempts.excluded.lock().unwrap().contains(&key)
            || habit == Some((Habits::EXCLUDED, Habits::EXCLUDED))
            || is_excluded(&parent, &key, surroundings)
        {
            drop(habits);
            self.magasin.excluded.push(key);
            return Ok(None);
        }

        let mut sorted_deps: Vec<&Arc<Place>> = deps.iter().collect();
        sorted_deps.sort_by(|a, b| a.name.cmp(&b.name));
        let mut free = None;
        let mut ready = None;
        let mut unverified = Vec::new();
        // Suitable if the dependencies that are being built by someone else turn out to be the ones that it was built with.
        let mut doubtful = None;
        for n in 0..MAX_PLACES {
            let name = format!("{key}-{n:02}");
            let dir = parent.join(&name);
            let Some(entry) = Entry::load(&dir) else {
                if !dir.exists() {
                    free.get_or_insert(name);
                    break;
                }
                // If it is damaged, someone may still be using it.
                if !Entry::exists(&dir) && !is_abandoned(&dir) {
                    free.get_or_insert(name);
                }
                continue;
            };
            let same_deps = sorted_deps.len() == entry.deps.len()
                && sorted_deps.iter().zip(&entry.deps).all(|(dep, (name, nonce))| {
                    dep.name == *name && dep.nonce.get().is_none_or(|known| known == nonce)
                });
            if !same_deps || !entry.reads_the_same(surroundings) {
                continue;
            }
            if deps.iter().any(|dep| dep.nonce.get().is_none()) {
                doubtful.get_or_insert(name);
                continue;
            }
            if !runs_script {
                if entry.files_are_the_same() {
                    ready = Some((name, entry.nonce));
                    break;
                }
                continue;
            }
            let files = entry.files_now();
            let contexts = entry::contexts(&dir);
            let is_known = contexts.iter().any(|(context, known)| {
                *known == files
                    && (*context == surroundings.context
                        || habit == Some((name.as_str(), entry.nonce.as_str())))
            });
            if is_known {
                ready = Some((name, entry.nonce));
                break;
            }
            unverified.push((name, entry.nonce));
        }

        let place = |name: String, state: State, nonce: Option<String>, deps| {
            let dir = parent.join(&name);
            let vars = if is_macro(unit) {
                // Once a macro is built, only its own code matters. If it isn't, see `Builder::check_macro`.
                match state {
                    State::Ready => surroundings.vars_named_in(&dir, &macro_files(&dir)?)?,
                    _ => Vec::new(),
                }
            } else {
                vars
            };
            let out_dir = if runs_script {
                let root = match unit.profile.root {
                    crate::workspace::profiles::ProfileRoot::Release => "release",
                    crate::workspace::profiles::ProfileRoot::Debug => "debug",
                };
                dir.join(entry::SCRIPT_ROOT)
                    .join(root)
                    .join("build")
                    .join(package.name().as_str())
                    .join(&key[..16])
                    .join("out")
            } else {
                dir.join("out")
            };
            let place = Place {
                out_dir,
                name,
                key: key.clone(),
                dir,
                state,
                deps,
                nonce: OnceLock::new(),
                vars,
                snapshot,
            };
            if let Some(nonce) = nonce {
                _ = place.nonce.set(nonce);
            }
            CargoResult::Ok(Arc::new(place))
        };
        // The most recent one is the most likely to be the right one.
        let last = unverified.pop();
        let place = match (ready, last, doubtful.or(free)) {
            (Some((name, nonce)), _, _) => {
                Entry::mark_used(&parent.join(&name));
                place(name, State::Ready, Some(nonce), deps)?
            }
            // The dependencies are all complete, so nothing is doubtful.
            (None, Some((name, nonce)), Some(side)) => {
                let state = State::Unverified {
                    side: parent.join(side),
                    others: unverified
                        .into_iter()
                        .map(|(name, _)| parent.join(name))
                        .collect(),
                };
                place(name, state, Some(nonce), deps)?
            }
            (None, None, Some(name)) => place(name, State::Missing, None, deps)?,
            (None, _, None) => return Ok(None),
        };
        Ok(Some(place))
    }
}

/// Whether the unit is a procedural macro that rustc can execute.
fn is_macro(unit: &Unit) -> bool {
    unit.target.proc_macro() && unit.mode == CompileMode::Build
}

fn macro_files(dir: &Path) -> CargoResult<Vec<PathBuf>> {
    let mut files = Vec::new();
    for entry in fs::read_dir(dir.join("out"))? {
        let path = entry?.path();
        if path.extension().is_some_and(|ext| ext == "so") {
            files.push(path);
        }
    }
    Ok(files)
}

fn exclusion_path(parent: &Path, key: &str) -> PathBuf {
    parent.join(format!("{key}.excluded"))
}

/// The file contains the contexts in which the unit is excluded, or this if it's all of them.
const ALWAYS: &str = "always";
/// A build script can also have failed by accident. After that, new projects try again.
const FAILURE_LASTS: Duration = Duration::from_secs(24 * 3600);

fn is_excluded(parent: &Path, key: &str, surroundings: &Surroundings) -> bool {
    let path = exclusion_path(parent, key);
    let Ok(contexts) = fs::read_to_string(&path) else {
        return false;
    };
    let is_recent = || {
        let modified = fs::metadata(&path).and_then(|meta| meta.modified());
        modified.is_ok_and(|time| time.elapsed().is_ok_and(|age| age < FAILURE_LASTS))
    };
    contexts.lines().any(|context| context == ALWAYS)
        || contexts.lines().any(|context| context == surroundings.context) && is_recent()
}

/// Everything it takes to build a unit in the store from another thread.
struct Builder {
    place: Arc<Place>,
    unit: String,
    surroundings: Arc<Surroundings>,
    attempts: Arc<Attempts>,
    /// The main outputs, relative to the directory of the place.
    outputs: Vec<PathBuf>,
    /// Where to find out what the unit depends on.
    source: Source,
    is_macro: bool,
    pkg_root: PathBuf,
    /// The directories where nothing changes.
    immutable: Vec<PathBuf>,
    /// Displays what rustc has said.
    replay: Option<Work>,
}

enum Source {
    /// The information that Cargo keeps from what rustc says.
    DepInfo { path: PathBuf, build_root: PathBuf },
    /// The output of the build script that has just run, and the variables that Cargo gives it.
    Script(Arc<Mutex<Option<BuildOutput>>>, HashSet<String>),
}

/// The job for a unit that is in the store.
pub fn job(
    build_runner: &mut BuildRunner<'_, '_>,
    unit: &Unit,
    exec: &Arc<dyn Executor>,
) -> CargoResult<Job> {
    let place = Arc::clone(build_runner.files().place(unit).unwrap());
    let runs_script = unit.mode.is_run_custom_build();
    let output = Arc::new(Mutex::new(None));
    let side = match &place.state {
        State::Unverified { side, .. } => side,
        _ => &place.dir,
    };

    let fresh = if runs_script {
        custom_build::fresh_work(build_runner, unit, place.is_built())
    } else {
        super::fresh_work(build_runner, unit)?
    };
    if let State::Ready = place.state {
        let mut job = Job::new_fresh();
        job.before(fresh);
        return Ok(job);
    }

    let work = if runs_script {
        let out_dir = side.join(place.out_dir.strip_prefix(&place.dir)?);
        custom_build::script_work(
            build_runner,
            unit,
            &out_dir,
            &side.join("run"),
            Some(Arc::clone(&output)),
        )?
    } else {
        super::rustc(build_runner, unit, exec, None)?.then(super::link_targets(build_runner, unit, false)?)
    };

    let outputs = if runs_script {
        vec![PathBuf::from("run/stdout")]
    } else {
        build_runner
            .outputs(unit)?
            .iter()
            .filter(|output| {
                !matches!(output.flavor, FileFlavor::DebugInfo | FileFlavor::Auxiliary)
            })
            .map(|output| Ok(output.path.strip_prefix(&place.dir)?.to_path_buf()))
            .collect::<CargoResult<_>>()?
    };
    let source = if runs_script {
        let magasin = build_runner.magasin.as_ref().unwrap();
        let cmd = custom_build::script_command(build_runner, unit)?;
        let given = cmd
            .get_envs()
            .keys()
            .filter(|name| !magasin.surroundings.is_configured(name))
            .cloned()
            .chain(["OUT_DIR".to_string()])
            .collect();
        Source::Script(output, given)
    } else {
        Source::DepInfo {
            path: fingerprint::dep_info_loc(build_runner, unit),
            build_root: build_runner.bcx.ws.build_dir().into_path_unlocked(),
        }
    };
    let magasin = build_runner.magasin.as_ref().unwrap();
    let gctx = build_runner.bcx.gctx;
    let replay = place.is_quiet().then(|| {
        super::replay_output_cache(
            unit.pkg.package_id(),
            super::ManifestErrorContext::new(build_runner, unit),
            &unit.target,
            build_runner.files().message_cache_path(unit),
            super::OutputOptions::for_fresh(build_runner, unit),
        )
    });
    let builder = Builder {
        unit: format!("{} {:?} {:?}", unit.pkg, unit.mode, unit.target.kind()),
        surroundings: Arc::clone(&magasin.surroundings),
        attempts: Arc::clone(&magasin.attempts),
        outputs,
        source,
        is_macro: is_macro(unit),
        pkg_root: match &place.snapshot {
            Some(snapshot) => snapshot.pkg_root.clone(),
            None => unit.pkg.root().to_path_buf(),
        },
        replay,
        immutable: vec![
            magasin.root.clone(),
            gctx.registry_source_path().into_path_unlocked(),
            gctx.git_checkouts_path().into_path_unlocked(),
            build_runner.bcx.target_data.info(unit.kind).sysroot.clone(),
        ],
        place,
    };
    Ok(Job::new_dirty(
        Work::new(move |state| builder.run(state, work, fresh)),
        DirtyReason::FreshBuild,
    ))
}

impl Builder {
    fn run(mut self, state: &JobState<'_, '_>, work: Work, fresh: Work) -> CargoResult<()> {
        match &self.place.state {
            State::Ready => fresh.call(state),
            State::Missing => {
                let replay = self.replay.take();
                self.build(state, work, fresh, replay)
            }
            State::Unverified { side, others } => self.verify(state, side, others, work, fresh),
        }
    }

    fn build(
        &self,
        state: &JobState<'_, '_>,
        work: Work,
        fresh: Work,
        replay: Option<Work>,
    ) -> CargoResult<()> {
        let dir = &self.place.dir;
        // If someone else is building the same thing, waiting is faster than doing the same.
        let _lock = lock(dir)?;
        if Entry::exists(dir) {
            let Some(entry) = Entry::load(dir).filter(|entry| self.agrees_with(entry)) else {
                info!("{} isn't suitable after all", self.place.name);
                return Err(Replan.into());
            };
            _ = self.place.nonce.set(entry.nonce);
            self.check_macro()?;
            return fresh.call(state);
        }
        if entry::is_started(dir) {
            // See `is_abandoned`.
            return Err(Replan.into());
        }
        paths::create_dir_all(&self.place.out_dir)?;
        paths::create_dir_all(self.place.fingerprint_dir())?;
        let nonce = new_nonce();
        _ = self.place.nonce.set(nonce.clone());
        let started = SystemTime::now();
        match self.source {
            Source::DepInfo { .. } => {
                // If it fails, what is there stays: others can already be reading the metadata.
                let result = work.call(state);
                if self.place.snapshot.is_some() {
                    // It may be because it's a copy.
                    if let Err(error) = result {
                        info!("{} has failed in the store: {error:?}", self.place.name);
                        return self.exclude(Exclusion::Failed);
                    }
                    if knows_where_it_is(&self.place.out_dir)? {
                        return self.exclude(Exclusion::Unsuitable);
                    }
                } else {
                    result?;
                }
                self.complete(dir, nonce, started);
                if let Some(replay) = replay {
                    replay.call(state)?;
                }
                self.check_macro()
            }
            Source::Script(..) => {
                self.run_script(state, dir, work)?;
                self.complete(dir, nonce, started);
                fresh.call(state)
            }
        }
    }

    /// If a macro that has just been built may read some of the environment, those that depend on it have to know.
    fn check_macro(&self) -> CargoResult<()> {
        let dir = &self.place.dir;
        if self.is_macro
            && let vars = self.surroundings.vars_named_in(dir, &macro_files(dir)?)?
            && !vars.is_empty()
        {
            info!("{} may read {vars:?}", self.place.name);
            return Err(Replan.into());
        }
        Ok(())
    }

    /// Runs a build script again, to know whether it gives the same thing as what is already there.
    fn verify(
        &self,
        state: &JobState<'_, '_>,
        side: &Path,
        others: &[PathBuf],
        work: Work,
        fresh: Work,
    ) -> CargoResult<()> {
        let dir = &self.place.dir;
        let _lock = lock(side)?;
        if let Some(entry) = Entry::load(dir)
            && self.is_known(dir, &entry)
        {
            return fresh.call(state);
        }
        if entry::is_started(side) {
            // Someone else has done it, and it's not the same.
            return Err(Replan.into());
        }
        paths::create_dir_all(side.join(self.place.out_dir.strip_prefix(dir)?))?;
        let started = SystemTime::now();
        self.run_script(state, side, work)?;
        for result in std::iter::once(dir).chain(others) {
            if let Some(entry) = Entry::load(result)
                && entry::same_result(result, side)
            {
                entry::clear(side)?;
                entry::add_context(result, &self.surroundings.context, &entry.files_now())?;
                if result == dir {
                    return fresh.call(state);
                }
                return Err(Replan.into());
            }
        }
        info!("{} is different in this context", self.place.name);
        self.complete(side, new_nonce(), started);
        Err(Replan.into())
    }

    fn run_script(&self, state: &JobState<'_, '_>, dir: &Path, work: Work) -> CargoResult<()> {
        if let Err(error) = work.call(state) {
            info!("{} has failed in the store: {error:?}", self.place.name);
            entry::clear(dir)?;
            return self.exclude(Exclusion::Failed);
        }
        let out_dir = dir.join(self.place.out_dir.strip_prefix(&self.place.dir)?);
        if entry::has_escaped(dir, &out_dir) {
            entry::clear(dir)?;
            return self.exclude(Exclusion::Unsuitable);
        }
        let Source::Script(output, _) = &self.source else {
            unreachable!()
        };
        let output = output.lock().unwrap();
        let output = output.as_ref().unwrap();
        if let Some(snapshot) = &self.place.snapshot {
            // Files of the project that aren't in the copy, or a path in the copy that would end up somewhere.
            let is_out = |path: &PathBuf| {
                let path = paths::normalize_path(&self.pkg_root.join(path));
                path.starts_with(&snapshot.root) && !path.starts_with(&self.pkg_root)
            };
            let mentions = format!("{output:?}").replace(
                &format!("{:?}", output.rerun_if_changed),
                "",
            );
            if output.rerun_if_changed.iter().any(is_out)
                || mentions.contains(&*snapshot.root.to_string_lossy())
                || !snapshot.is_intact()
            {
                return self.exclude(Exclusion::Unsuitable);
            }
        }
        let vars = &output.rerun_if_env_changed;
        if vars.iter().any(|name| self.surroundings.is_sealed(name)) {
            entry::clear(dir)?;
            return self.exclude(Exclusion::Unsuitable);
        }
        Ok(())
    }

    /// The unit isn't for the store after all.
    fn exclude(&self, exclusion: Exclusion) -> CargoResult<()> {
        info!("{} excluded: {exclusion:?}", self.place.name);
        self.attempts
            .excluded
            .lock()
            .unwrap()
            .insert(self.place.key.clone());
        self.save_exclusion(exclusion);
        Err(Replan.into())
    }

    fn save_exclusion(&self, exclusion: Exclusion) {
        let context = match exclusion {
            Exclusion::Unsuitable => ALWAYS,
            Exclusion::Failed => &self.surroundings.context,
        };
        let path = exclusion_path(self.place.dir.parent().unwrap(), &self.place.key);
        drop(append(&path, &format!("{context}\n")));
    }

    /// Whether the result of someone else is good for this project too.
    fn agrees_with(&self, entry: &Entry) -> bool {
        let is_script = matches!(self.source, Source::Script(..));
        entry.deps == self.deps()
            && entry.reads_the_same(&self.surroundings)
            && entry.files_are_the_same()
            && (!is_script || self.is_known(&self.place.dir, entry))
    }

    /// Whether this result of the build script is known to be the right one in this context.
    fn is_known(&self, dir: &Path, entry: &Entry) -> bool {
        let context = (self.surroundings.context.clone(), entry.files_now());
        entry::contexts(dir).contains(&context)
    }

    /// The place and the nonce of the dependencies, in the order of the entries.
    fn deps(&self) -> Vec<(String, String)> {
        let nonce = |dep: &Place| dep.nonce.get().cloned().unwrap_or_default();
        let mut deps: Vec<_> = self
            .place
            .deps
            .iter()
            .map(|dep| (dep.name.clone(), nonce(dep)))
            .collect();
        deps.sort();
        deps
    }

    /// Makes what has just been built in `dir` available to the others. If that's impossible, it's still good for this build.
    fn complete(&self, dir: &Path, nonce: String, started: SystemTime) {
        let is_script = matches!(self.source, Source::Script(..));
        let outputs: Vec<_> = self.outputs.iter().map(|path| dir.join(path)).collect();
        let entry = self.declared(dir).and_then(|declared| {
            Entry::new(
                dir,
                self.unit.clone(),
                nonce,
                self.deps(),
                declared,
                &outputs,
                &self.surroundings,
                started,
            )
        });
        let entry = match entry {
            Ok(entry) => entry,
            Err(error) => {
                info!("{} can't be shared: {error:?}", self.place.name);
                return self.save_exclusion(Exclusion::Unsuitable);
            }
        };
        let save = || -> CargoResult<()> {
            if is_script {
                entry::add_context(dir, &self.surroundings.context, &entry.files_now())?;
            }
            entry.save(dir)
        };
        if let Err(error) = save() {
            info!("{} can't be written: {error:?}", self.place.name);
        }
    }

    fn declared(&self, dir: &Path) -> CargoResult<Declared> {
        let mut declared = match &self.source {
            Source::Script(output, given) => {
                let output = output.lock().unwrap();
                let output = output.as_ref().context("no output")?;
                Declared {
                    // The others are in the key.
                    env: output
                        .rerun_if_env_changed
                        .iter()
                        .filter(|name| !given.contains(*name))
                        .cloned()
                        .collect(),
                    files: output.rerun_if_changed.clone(),
                }
            }
            Source::DepInfo { path, build_root } => {
                let info = parse_dep_info(&self.pkg_root, build_root, path)?
                    .context("no information about the dependencies")?;
                Declared {
                    // The others are in the key.
                    env: info
                        .env
                        .into_iter()
                        .map(|(name, _)| name)
                        .filter(|name| {
                            !ManifestMetadata::should_track(name) && name != crate::CARGO_ENV
                        })
                        .collect(),
                    files: info.files.into_keys().collect(),
                }
            }
        };
        declared.env.sort();
        declared.env.dedup();
        for path in &mut declared.files {
            *path = paths::normalize_path(&self.pkg_root.join(&*path));
        }
        declared.files.retain(|path| {
            !path.starts_with(dir) && !self.immutable.iter().any(|dir| path.starts_with(dir))
        });
        declared.files.sort();
        declared.files.dedup();
        Ok(declared)
    }
}

/// Whether the code that was compiled there contains the path of its sources, and could look for something there later.
fn knows_where_it_is(out_dir: &Path) -> CargoResult<bool> {
    for entry in fs::read_dir(out_dir)? {
        let path = entry?.path();
        if path.extension().is_some_and(|ext| ext == "d") {
            let info = fingerprint::parse_rustc_dep_info(&path)?;
            let is_path = |name: &str| name == "CARGO_MANIFEST_DIR" || name == "CARGO_MANIFEST_PATH";
            if info.env.iter().any(|(name, _)| is_path(name)) {
                return Ok(true);
            }
        }
    }
    Ok(false)
}

/// Whether a build was interrupted here.
///
/// Such a place isn't used again: a rustc whose Cargo was killed can go on writing there for some time.
fn is_abandoned(dir: &Path) -> bool {
    entry::is_started(dir)
        && open_lock(dir).is_ok_and(|file| flock::try_lock_exclusive(&file).is_ok())
        // In case it has just been completed.
        && !Entry::exists(dir)
}

/// Waits for the others that build the same thing, if there are.
fn lock(dir: &Path) -> CargoResult<fs::File> {
    paths::create_dir_all(dir)?;
    let file = open_lock(dir)?;
    flock::lock_exclusive(&file)
        .with_context(|| format!("failed to lock {}", dir.display()))?;
    Ok(file)
}

fn open_lock(dir: &Path) -> CargoResult<fs::File> {
    let path = dir.join(entry::LOCK);
    OpenOptions::new()
        .create(true)
        .truncate(false)
        .write(true)
        .open(&path)
        .with_context(|| format!("failed to open {}", path.display()))
}

fn new_nonce() -> String {
    format!("{:016x}", rand::random::<u64>())
}

/// The places that a project uses for its build scripts, in a file of its `target` directory: as without a store, what they
/// don't declare only matters the first time.
struct Habits {
    path: PathBuf,
    /// For each key, the name of the place and its nonce.
    places: HashMap<String, (String, String)>,
    changed: bool,
}

impl Habits {
    /// Instead of the name of the place and of its nonce, if the unit is in the project.
    const EXCLUDED: &str = "-";

    fn load(build_root: &Path) -> Habits {
        let path = build_root.join(".magasin");
        let text = fs::read_to_string(&path).unwrap_or_default();
        let places = text
            .lines()
            .filter_map(|line| {
                let mut words = line.split(' ');
                let mut word = || words.next().map(|word| word.to_string());
                Some((word()?, (word()?, word()?)))
            })
            .collect();
        Habits {
            path,
            places,
            changed: false,
        }
    }

    fn get(&self, key: &str) -> Option<(&str, &str)> {
        let (name, nonce) = self.places.get(key)?;
        Some((name, nonce))
    }

    fn set(&mut self, key: &str, name: &str, nonce: &str) {
        if self.get(key) != Some((name, nonce)) {
            let place = (name.to_string(), nonce.to_string());
            self.places.insert(key.to_string(), place);
            self.changed = true;
        }
    }

    fn save(&self) {
        if !self.changed {
            return;
        }
        let mut lines: Vec<_> = self
            .places
            .iter()
            .map(|(key, (name, nonce))| format!("{key} {name} {nonce}\n"))
            .collect();
        lines.sort();
        drop(paths::write_atomic(&self.path, lines.concat()));
    }
}
