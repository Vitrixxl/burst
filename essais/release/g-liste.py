"""Ce que coûte à chaque build la liste des fichiers d'une session (fs.rs : is_complete et save_list_of_files), en microsecondes, sur les vraies sessions d'un projet construit en debug.
arguments : chaîne, projets… ; FS=<compiler/rustc_incremental/src/persist/fs.rs de la version à mesurer>. Le même code que dans rustc, dans un petit programme : -Ztime-passes s'arrête à la milliseconde."""
import glob, os, re, shutil, subprocess, sys
tc, projets = sys.argv[1], sys.argv[2:]; P = os.path.expanduser('~/.cache/rustc-rapide/graphe'); B = tc if tc.startswith('/') else f'{P}/tc/{tc}/bin'; S = f'{P}/target/liste-{os.path.basename(tc)}'; shutil.rmtree(S, ignore_errors=True); os.makedirs(S)
src = open(os.environ['FS']).read()
i = src.index('/// Writes down which files there are in the directory of a session'); j = src.index('/// The files that contained the modules of this crate the last time')
code = src[i:j].replace('incr_comp_session: &IncrCompSession', 'directory: &Path').replace('    let Some(directory) = incr_comp_session.old_session_directory.as_deref() else { return true };\n', '').replace('IncrCompSession::INTERFACE_USES', '"interface-uses"').replace('debug!', 'eprintln!')
open(S + '/m.rs', 'w').write('''#![allow(dead_code)]
use std::{fs as std_fs, hash::Hasher, io::{self, ErrorKind}, path::Path, time::Instant};
const LIST_FILENAME: &str = "files.txt"; const WORK_PRODUCTS_FILENAME: &str = "work-products.bin";
#[derive(Default)] struct FxHasher(u64);
impl Hasher for FxHasher { fn write(&mut self, b: &[u8]) { for c in b.chunks(8) { let mut a = [0; 8]; a[..c.len()].copy_from_slice(c); self.0 = (self.0.rotate_left(5) ^ u64::from_le_bytes(a)).wrapping_mul(0xf1357aea2e62a9c5); } } fn finish(&self) -> u64 { self.0 } }
''' + code + '''
fn main() { for d in std::env::args().skip(1) { let d = Path::new(&d); let (mut a, mut b) = (vec![], vec![]);
  for _ in 0..301 { let t = Instant::now(); save_list_of_files(d).unwrap(); a.push(t.elapsed().as_nanos()); std_fs::remove_file(d.join(LIST_FILENAME)).unwrap(); save_list_of_files(d).unwrap(); let t = Instant::now(); let ok = is_complete(d); b.push(t.elapsed().as_nanos()); assert!(ok); std_fs::remove_file(d.join(LIST_FILENAME)).unwrap(); }
  a.sort(); b.sort(); let n = std_fs::read_dir(d).unwrap().count(); let t: u64 = std_fs::read_dir(d).unwrap().map(|f| f.unwrap().metadata().unwrap().len()).sum();
  println!("{} fichiers, {} Mo : vérifier {:.0} µs, écrire {:.0} µs (pires sur 301 : {:.0} et {:.0})", n, t >> 20, b[150] as f64 / 1e3, a[150] as f64 / 1e3, b[300] as f64 / 1e3, a[300] as f64 / 1e3); } }
''')
e = {k: v for k, v in os.environ.items() if not k.startswith(('CARGO', 'RUST'))}; subprocess.run([B + '/rustc', '--edition=2024', '-O', S + '/m.rs', '-o', S + '/m'], check=True, env=e)
e |= {'RUSTC': B + '/rustc', 'CARGO_BUILD_RUSTC_WRAPPER': '', 'CARGO_MAGASIN': '0', 'CARGO_SEMIS': '0', 'RUSTFLAGS': '-Clinker-features=-lld --cap-lints=warn', 'CARGO_BUILD_JOBS': '4'}
for p in projets:
    shutil.copytree(f'{P}/bench/{p}', f'{S}/{p}', symlinks=True)
    if p == 'fleet': os.symlink(f'{P}/bench/api', S + '/api')
    r = subprocess.run(['nice', '-n', '19', B + '/cargo', 'build', '--offline'], cwd=f'{S}/{p}', env=e | {'CARGO_TARGET_DIR': f'{S}/{p}-t'}, capture_output=True, text=True); r.returncode and sys.exit(r.stderr[-2000:])
    ds = sorted((d for d in glob.glob(f'{S}/{p}-t/debug/incremental/*/s-*') if os.path.isdir(d)), key=lambda d: -len(os.listdir(d)))
    for d in ds[:2] + ds[len(ds) // 2:][:1]: print(p, re.sub(r'-[0-9a-z]+$', '', os.path.basename(os.path.dirname(d))), ':', subprocess.run([S + '/m', d], capture_output=True, text=True, check=True).stdout.strip(), flush=True)
    shutil.rmtree(f'{S}/{p}-t')
shutil.rmtree(S)
