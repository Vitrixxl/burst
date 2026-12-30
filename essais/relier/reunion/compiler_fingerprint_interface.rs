//! Sparing the units whose dependencies have only changed in ways that they can't observe.
//!
//! A change in the body of a function rarely matters to the crates that depend on the one it's in: compiling them again would
//! give the same result. rustc tells when that is the case. With `RUSTC_INTERFACE_USES`:
//!
//! - the header of the `.rmeta` file that it writes contains a hash of what other crates can observe, the *interface*, and the
//!   position of a list of *facts*, which are finer-grained: one hash for the MIR of each generic function, and so on;
//! - it writes to the file that the variable names which crates it has loaded, with the hash of their interface, and which of
//!   their facts it has looked at.
//!
//! See `compiler/rustc_metadata/src/rmeta/interface.rs` in the sources of rustc for the details.
//!
//! So when the only reason to compile a unit again is that dependencies were, [`InterfaceCheck`] compares the second with the
//! first, once these dependencies are done. If they agree, the unit is as good as fresh. The units that link contain the object
//! code of their dependencies: they are linked again, but not compiled, see [`relink`].
//!
//! [`relink`]: crate::compiler::relink

use std::fs::File;
use std::io::{Read, Seek, SeekFrom};
use std::path::{Path, PathBuf};

use cargo_util::paths;
use tracing::debug;

use crate::compiler::build_runner::OutputFile;
use crate::compiler::relink::is_relinkable;
use crate::compiler::{BuildRunner, CompileMode, FileFlavor, Unit};
use crate::util::CargoResult;
use crate::util::data_structures::{HashMap, HashSet};

/// The variable that names the file where rustc writes what it has used.
pub const USES_ENV: &str = "RUSTC_INTERFACE_USES";

/// Magic number and version of the metadata, from `rustc_metadata::METADATA_HEADER`. Any other rustc has another one.
const RMETA_HEADER: &[u8; 8] = b"rust\0\0\0\x6f";
/// Before the interface hash, there are two positions and the hash of the whole metadata.
const INTERFACE_OFFSET: usize = 8 + 8 + 8 + 16;
/// The interface hash, the position of the facts and the identifier of the crate.
const INTERFACE_LEN: usize = 16 + 8 + 8;

const USES_HEADER: &[u8; 16] = b"rustc uses v2\0\0\0";

/// The value of a fact that rustc didn't find, and doesn't know why.
const UNKNOWN: u64 = u64::MAX;
/// The value of a fact that there wasn't, which has to stay that way.
const ABSENT: u64 = u64::MAX - 1;

/// Whether to find out what this unit observes of its dependencies, and the ones that depend on it observe of it.
pub fn is_tracked(build_runner: &BuildRunner<'_, '_>, unit: &Unit) -> bool {
    can_track(build_runner, unit)
        && match unit.mode {
            CompileMode::Build => unit.target.is_lib() && !unit.requires_upstream_objects(),
            CompileMode::Check { .. } => !unit.target.is_custom_build(),
            _ => false,
        }
}

/// The conditions of [`is_tracked`] and [`is_relinkable`] that have nothing to do with the kind of unit.
pub fn can_track(build_runner: &BuildRunner<'_, '_>, unit: &Unit) -> bool {
    let gctx = build_runner.bcx.gctx;
    // Other packages don't change, except for a reason that is part of the fingerprint.
    unit.is_local()
        && build_runner.files().place(unit).is_none()
        && !unit.artifact.is_true()
        && !gctx.cli_unstable().fine_grain_locking
        && !gctx.get_env("CARGO_SPARE_UNITS").is_ok_and(|v| v == "0")
}

/// Where rustc writes what this unit has observed.
pub fn uses_path(build_runner: &BuildRunner<'_, '_>, unit: &Unit) -> PathBuf {
    build_runner.files().fingerprint_file_path(unit, "uses-")
}

/// What it takes to know whether a unit would come out the same as last time, given its dependencies.
#[derive(Clone, Debug)]
pub struct InterfaceCheck {
    uses: PathBuf,
    /// When the unit was last compiled, by this version of Cargo or another one.
    timestamp: PathBuf,
    /// The metadata of all the libraries that the unit depends on, directly or not.
    rmetas: Vec<PathBuf>,
    /// The ones that can't be compared: the procedural macros, which can be used from anywhere if they are exported again.
    opaque: Vec<PathBuf>,
    /// Whether the unit contains the object code of its dependencies, so that it has to be linked again in any case.
    links: bool,
    /// What rustc had to say last time.
    messages: PathBuf,
    /// The directory that the paths in the messages are relative to.
    cwd: PathBuf,
    pkg_root: PathBuf,
    /// The directories of the local packages among the dependencies.
    dep_roots: Vec<PathBuf>,
}

impl InterfaceCheck {
    /// Returns `None` if this unit isn't one that can be spared.
    pub fn new(
        build_runner: &BuildRunner<'_, '_>,
        unit: &Unit,
    ) -> CargoResult<Option<InterfaceCheck>> {
        let links = is_relinkable(build_runner, unit);
        if !links && !is_tracked(build_runner, unit) {
            return Ok(None);
        }

        let mut rmetas = Vec::new();
        let mut opaque = Vec::new();
        let mut dep_roots = Vec::new();
        let mut seen: HashSet<&Unit> = HashSet::default();
        let mut stack: Vec<&Unit> = vec![unit];
        while let Some(parent) = stack.pop() {
            for dep in build_runner.unit_deps(parent) {
                let dep = &dep.unit;
                // Not the build scripts, nor the programs that a test runs.
                if !dep.target.is_linkable() || !seen.insert(dep) {
                    continue;
                }
                let outputs = build_runner.outputs(dep)?;
                match outputs.iter().find(|o| o.flavor == FileFlavor::Rmeta) {
                    Some(rmeta) => rmetas.push(rmeta.path.clone()),
                    None => {
                        // The others don't always exist.
                        let is_code = |o: &&OutputFile| o.flavor == FileFlavor::Linkable;
                        let mut code = outputs.iter().filter(is_code).peekable();
                        if code.peek().is_none() {
                            return Ok(None);
                        }
                        opaque.extend(code.map(|output| output.path.clone()));
                    }
                }
                if dep.target.proc_macro() {
                    continue;
                }
                stack.push(dep);
                if dep.is_local() && dep.pkg.root() != unit.pkg.root() {
                    dep_roots.push(dep.pkg.root().to_path_buf());
                }
            }
        }

        Ok(Some(InterfaceCheck {
            uses: uses_path(build_runner, unit),
            timestamp: build_runner
                .files()
                .fingerprint_dir(unit)
                .join("invoked.timestamp"),
            rmetas,
            opaque,
            links,
            messages: build_runner.files().message_cache_path(unit),
            cwd: build_runner.bcx.ws.root().to_path_buf(),
            pkg_root: unit.pkg.root().to_path_buf(),
            dep_roots,
        }))
    }

    /// Whether the unit has to be linked again, even if [`Self::is_unchanged`].
    pub fn links(&self) -> bool {
        self.links
    }

    /// Whether this file was written by the last compilation of the unit. Another version of Cargo doesn't know about it, and
    /// would leave it as it is.
    pub fn is_current(&self, path: &Path) -> bool {
        match (paths::mtime(path), paths::mtime(&self.timestamp)) {
            (Ok(written), Ok(compiled)) => written >= compiled,
            _ => false,
        }
    }

    /// Whether the unit would come out the same if it was compiled again. When in doubt, the answer is no.
    pub fn is_unchanged(&self) -> bool {
        let result = self.find_change();
        match &result {
            None => debug!("spared: {:?}", self.uses),
            Some(change) => debug!("not spared: {:?} because of {change}", self.uses),
        }
        result.is_none()
    }

    fn find_change(&self) -> Option<String> {
        let Some(uses) = paths::read_bytes(&self.uses)
            .ok()
            .and_then(|b| parse_uses(&b))
        else {
            return Some("no record of what it uses".to_string());
        };
        if !self.is_current(&self.uses) {
            return Some("an outdated record of what it uses".to_string());
        }
        for path in &self.opaque {
            match (paths::mtime(path), paths::mtime(&self.uses)) {
                (Ok(dep), Ok(uses)) if dep <= uses => {}
                _ => return Some(format!("{path:?}, which is more recent")),
            }
        }
        let mut found = 0;
        for path in &self.rmetas {
            let Ok(mut rmeta) = Rmeta::open(path) else {
                return Some(format!("{path:?}, unreadable"));
            };
            // Otherwise, the dependency isn't used at all.
            let Some(used) = uses.get(&rmeta.id) else {
                continue;
            };
            found += 1;
            if used.interface != rmeta.interface {
                return Some(format!("the interface of {path:?}"));
            }
            if used.facts.is_empty() {
                continue;
            }
            let Ok(facts) = rmeta.read_facts() else {
                return Some(format!("{path:?}, unreadable"));
            };
            for (key, value) in &used.facts {
                let current = match facts.binary_search_by_key(key, |(key, _)| *key) {
                    Ok(i) => facts[i].1,
                    Err(_) => ABSENT,
                };
                if *value == UNKNOWN || current != *value {
                    return Some(format!("a fact about {path:?}: {key:x}"));
                }
            }
        }
        // rustc always loads the standard library on top of that, but a local crate can't be found missing.
        if found == 0 && !self.rmetas.is_empty() {
            debug!("none of the dependencies of {:?} are used", self.uses);
        }
        self.message_about_dependency()
    }

    /// The warnings of the unit are about to be displayed again. If one of them shows some code of a dependency, that can
    /// have changed, and moved.
    fn message_about_dependency(&self) -> Option<String> {
        let messages = paths::read(&self.messages).unwrap_or_default();
        const FIELD: &str = "\"file_name\":\"";
        for (start, _) in messages.match_indices(FIELD) {
            let name = &messages[start + FIELD.len()..];
            let name = &name[..name.find('"').unwrap_or(name.len())];
            let path = paths::normalize_path(&self.cwd.join(name));
            // The root of a package can be inside that of another one.
            let depth = |root: &Path| path.starts_with(root).then(|| root.components().count());
            let own = depth(&self.pkg_root);
            if name.contains('\\') || self.dep_roots.iter().any(|root| depth(root) > own) {
                return Some(format!("a message about {path:?}"));
            }
        }
        None
    }
}

struct Rmeta {
    file: File,
    id: u64,
    interface: [u8; 16],
    facts: u64,
}

impl Rmeta {
    fn open(path: &Path) -> CargoResult<Rmeta> {
        let mut file = File::open(path)?;
        let mut header = [0; INTERFACE_OFFSET + INTERFACE_LEN];
        file.read_exact(&mut header)?;
        if !header.starts_with(RMETA_HEADER) {
            anyhow::bail!("not the metadata of the expected rustc");
        }
        let fields = &header[INTERFACE_OFFSET..];
        Ok(Rmeta {
            file,
            interface: fields[..16].try_into().unwrap(),
            facts: read_u64(&mut &fields[16..]).unwrap(),
            id: read_u64(&mut &fields[24..]).unwrap(),
        })
    }

    /// Sorted by key.
    fn read_facts(&mut self) -> CargoResult<Vec<(u64, u64)>> {
        if self.facts == 0 {
            return Ok(Vec::new());
        }
        self.file.seek(SeekFrom::Start(self.facts))?;
        let mut bytes = Vec::new();
        self.file.read_to_end(&mut bytes)?;
        parse_facts(&mut &bytes[..]).ok_or_else(|| anyhow::format_err!("truncated"))
    }
}

struct Used {
    interface: [u8; 16],
    facts: Vec<(u64, u64)>,
}

fn read_u64(bytes: &mut &[u8]) -> Option<u64> {
    let (value, rest) = bytes.split_first_chunk::<8>()?;
    *bytes = rest;
    Some(u64::from_le_bytes(*value))
}

/// Their number, then for each of them its key and its value.
fn parse_facts(bytes: &mut &[u8]) -> Option<Vec<(u64, u64)>> {
    let count = read_u64(bytes)?;
    (0..count)
        .map(|_| Some((read_u64(bytes)?, read_u64(bytes)?)))
        .collect()
}

/// For each crate, by identifier, what was used of it.
fn parse_uses(bytes: &[u8]) -> Option<HashMap<u64, Used>> {
    let mut bytes = bytes.strip_prefix(USES_HEADER)?;
    let count = read_u64(&mut bytes)?;
    (0..count)
        .map(|_| {
            let id = read_u64(&mut bytes)?;
            let (interface, rest) = bytes.split_first_chunk::<16>()?;
            let interface = *interface;
            bytes = rest;
            let facts = parse_facts(&mut bytes)?;
            Some((id, Used { interface, facts }))
        })
        .collect()
}
