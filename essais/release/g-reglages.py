"""Défauts 4 et 5 de la relecture : -C codegen-units changé dans le même dossier d'unités, et un dossier du graphe qu'on ne peut pas faire. arguments : chaîne
4 : rustc directement, mêmes cache et sorties, 16, 2, 1, 4, 1, 16… unités : chaque programme doit être celui d'un build à froid avec ce réglage. 5 : rustc doit réussir sans rien dire, et donner le même programme."""
import collections, hashlib, os, shutil, subprocess, sys
tc = sys.argv[1]; P = os.path.expanduser('~/.cache/rustc-rapide/graphe'); B = tc if tc.startswith('/') else f'{P}/tc/{tc}'; W = f'{P}/target/reglages-{os.path.basename(tc)}'; subprocess.run(f'chmod -R u+rwX {W} 2>/dev/null; rm -rf {W}', shell=True); os.makedirs(W); C = collections.Counter()
def source(v): return 'fn main() { let n = std::env::args().count() as u32; ' + ' '.join(f'println!("{{}}", m{k}::f0(n));' for k in range(6)) + ' }\n' + ''.join(f'pub mod m{k} {{ use std::collections::BTreeMap; ' + ''.join(f'#[inline(never)] pub fn f{i}(x: u32) -> String {{ let mut m = BTreeMap::new(); m.insert(x, format!("{{x}}-{{:?}}", vec![{i}u8; {k + 1}])); if x > {v} {{ panic!("{i}") }} ' + (f'm.insert(x + 1, f{i + 1}(x)); ' if i < 9 else '') + 'format!("{m:?}") } ' for i in range(10)) + '}\n' for k in range(6))
def rustc(cache, unites, pre=None, avec=True):
    shutil.rmtree(W + '/o', ignore_errors=True); os.makedirs(W + '/o'); J = W + '/journal'; os.path.exists(J) and os.remove(J)
    e = {k: v for k, v in os.environ.items() if not k.startswith(('RUST', 'CARGO'))} | {'RUSTC_MODULE_CACHE': cache, 'RUSTC_MODULE_CACHE_LOG': J, 'XDG_CACHE_HOME': W + '/xdg', 'RUSTC_GRAPH_FREE': '100'} | ({'RUSTC_RELEASE_GRAPH': '1'} if avec else {}) | ({'LD_PRELOAD': pre} if pre else {})
    p = subprocess.run([B + '/bin/rustc', '--crate-name', 'x', '--edition=2024', 'x.rs', '--crate-type', 'bin', '--emit=dep-info,metadata,link', '-Copt-level=3', '-Cembed-bitcode=no', '-Cdebuginfo=1', f'-Ccodegen-units={unites}', '--out-dir', W + '/o'], cwd=W, env=e, capture_output=True, text=True)
    h = hashlib.sha256(open(W + '/o/x', 'rb').read()).hexdigest()[:16] if p.returncode == 0 else 'ÉCHEC'; return h, p.stderr.strip(), sum(l.startswith('graph\tfound') for l in open(J)) if os.path.exists(J) else 0
def verifie(quoi, a, b, dit='', n=0):
    C['cas'] += 1; C['reprises'] += n
    if a != b or dit: C['ÉCARTS'] += 1; print('ÉCART', quoi, a, b, dit[:300], flush=True)
open(W + '/x.rs', 'w').write(source(7)); refs = {}
def froid(u, v):
    if (u, v) not in refs: shutil.rmtree(W + '/froid', ignore_errors=True); refs[u, v] = rustc(W + '/froid', u)[0]
    return refs[u, v]
v = 7
for pas, u in enumerate((16, 2, 2, 16, 1, 4, 4, 1, 16, 16, 3, 1, 2, 16)):
    if pas % 3 == 2: v += 1; open(W + '/x.rs', 'w').write(source(v))
    a, dit, n = rustc(W + '/cache', u); verifie(f'4 : étape {pas}, {u} unités', a, froid(u, v), dit, n)
open(W + '/v.c', 'w').write('#include <errno.h>\nint flock(int f, int o) { errno = ENOTSUP; return -1; }\n'); subprocess.run(['cc', '-shared', '-fPIC', '-o', W + '/v.so', W + '/v.c'], check=True)
for quoi in ('graphe en lecture seule', 'un fichier à la place', 'crate en lecture seule', 'session illisible', 'verrou impossible', 'lecture seule dès le début', 'plus de place'):
    c = W + '/panne'; subprocess.run(f'chmod -R u+rwX {c} 2>/dev/null; rm -rf {c}', shell=True); pre = None; g = c + '/graph'
    if quoi == 'lecture seule dès le début': os.makedirs(g); os.chmod(g, 0o555)
    else:
        rustc(c, 16); k = next(f.path for f in os.scandir(g) if f.is_dir())
        if quoi.startswith('graphe'): shutil.rmtree(g); os.makedirs(g); os.chmod(g, 0o555)
        elif quoi.startswith('un fichier'): shutil.rmtree(g); open(g, 'w').close()
        elif quoi.startswith('crate'): os.chmod(k, 0o555)
        elif quoi.startswith('session'): [os.chmod(f.path, 0) for f in os.scandir(k) if f.is_dir()]
        elif quoi.startswith('verrou'): pre = W + '/v.so'
        else: pre = W + '/p.so'; open(W + '/p.c', 'w').write('#define _GNU_SOURCE\n#include <dlfcn.h>\n#include <errno.h>\n#include <string.h>\n#include <fcntl.h>\n#include <stdarg.h>\nint open64(const char *p, int f, ...) { va_list a; va_start(a, f); int m = va_arg(a, int); va_end(a); static int (*o)(const char *, int, ...); if (!o) o = dlsym(RTLD_NEXT, "open64"); if (strstr(p, "-working/") && (f & O_CREAT)) { errno = ENOSPC; return -1; } return o(p, f, m); }\n'); subprocess.run(['cc', '-shared', '-fPIC', '-o', W + '/p.so', W + '/p.c', '-ldl'], check=True)
    for t in range(2): v += 1; open(W + '/x.rs', 'w').write(source(v)); a, dit, n = rustc(c, 16, pre); verifie(f'5 : {quoi}, build {t + 1}', a, froid(16, v), dit, n)
# 6 : un fichier que seul l'assembleur lit. Il change, le code non, ou ailleurs seulement
ASM = {'global_asm': 'std::arch::global_asm!(".section .rodata.d,\\"a\\"", ".globl dodo", "dodo:", ".INCBIN \\"%s/data.bin\\"", ".text"); unsafe extern "C" { static dodo: u8; } #[inline(never)] pub fn lit(_: u32) -> u8 { unsafe { dodo } }',
       'asm générique': '#[inline] fn g<T: Into<u64>>(t: T) -> u8 { let p: *const u8; unsafe { std::arch::asm!(".pushsection .rodata.e,\\"a\\"", "2: .incbin \\"%s/data.bin\\"", ".popsection", "lea {}, [rip + 2b]", out(reg) p); *p.wrapping_add((t.into() & 0) as usize) } } #[inline(never)] pub fn lit(x: u32) -> u8 { g(x) }',
       'macro': 'std::arch::global_asm!(".macro lis a, b", ".\\\\a\\\\()\\\\b \\"%s/data.bin\\"", ".endm", ".section .rodata.f,\\"a\\"", ".globl dada", "dada:", "lis inc, bin", ".text"); unsafe extern "C" { static dada: u8; } #[inline(never)] pub fn lit(_: u32) -> u8 { unsafe { dada } }'}
for nom, asm in ASM.items():
    c = W + '/asm'; shutil.rmtree(c, ignore_errors=True)
    for t in range(5):
        open(W + '/data.bin', 'w').write(chr(65 + t) * 8); v += t % 2; t0 = source(v).replace('fn main() {', 'fn main() { println!("{}", lu::lit(1) as char);', 1) + 'pub mod lu { ' + asm % W + ' }\n'; open(W + '/x.rs', 'w').write(t0)
        a, dit, n = rustc(c, 16); dit2 = subprocess.run([W + '/o/x'], capture_output=True, text=True).stdout[:1] if a != 'ÉCHEC' else '?'; shutil.rmtree(W + '/froid', ignore_errors=True); b = rustc(W + '/froid', 16)[0]
        verifie(f'6 : {nom}, étape {t}' + ('' if dit2 == chr(65 + t) else f', ANCIEN CONTENU {dit2}'), a, b, dit, n)
subprocess.run(f'chmod -R u+rwX {W}; rm -rf {W}', shell=True); print(os.path.basename(tc), dict(C)); sys.exit(bool(C['ÉCARTS'] or not C['reprises']))
