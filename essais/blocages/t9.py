"""Blocages : des builds courts et variés, à froid et après modification, avec un détecteur de processus sans calcul.
arguments : chaîne, secondes, graine, [ouvriers=3], [filtre de mode]. Chaque blocage : réglages affichés, piles dans piles/, signature."""
from outil import *
import random, signal, threading, ctypes
tc, duree, graine = sys.argv[1], float(sys.argv[2]), int(sys.argv[3]); ouvriers = int(sys.argv[4]) if len(sys.argv) > 4 else 3; filtre = sys.argv[5] if len(sys.argv) > 5 else ''
TC.setdefault(tc, tc if tc.startswith('/') else R + '/tc/' + tc); CALME = 12
W = dossier(f't9-{os.path.basename(tc)}-{graine}'); 
# Les jetons du jobserver limitent déjà le calcul. Cantonner les fils cache les blocages : Cargo demande moins d'aides.
if 'FILS' in os.environ: os.sched_setaffinity(0, sorted(os.sched_getaffinity(0))[-int(os.environ['FILS']):])
# tout processus permet qu'on lise sa pile
open(W + '/p.c', 'w').write('#include <sys/prctl.h>\n__attribute__((constructor)) static void f(void) { prctl(PR_SET_PTRACER, PR_SET_PTRACER_ANY, 0, 0, 0); }\n'); subprocess.run(['cc', '-shared', '-fPIC', '-O1', '-o', W + '/p.so', W + '/p.c'], check=True)
verrou = threading.Lock(); compte = {}; signatures = {}; durees = []
MODES = {'check': (['check'], ''), 'build': (['build'], ''), 'test': (['test', '--no-run'], ''), 'check-tests': (['check', '--all-targets'], ''), 'release': (['build', '--release'], ''), 'thin': (['build', '--release'], 'lto = "thin"\n'), 'fat': (['build', '--release'], 'lto = "fat"\n'),
         'release-inc': (['build', '--release'], 'incremental = true\n'), 'thin-test': (['test', '--release', '--no-run'], 'lto = "thin"\n'), 'check-froid-seul': (['check'], '')}

def module(H, k, m, faute):
    d = H.choice(['', 'let inutile = 1;']); v = H.randrange(1000)
    t = f'''#[derive(Debug, Clone, PartialEq, Eq, Hash, Default, PartialOrd, Ord)] pub struct S{k} {{ pub a: u32, pub b: Vec<String>, pub c: Option<Box<S{k}>> }}
#[derive(Debug, Clone, Copy, PartialEq)] pub enum E{k} {{ Un, Deux(u8), Trois {{ x: i64 }} }}
pub trait T{k} {{ type Sortie: std::fmt::Debug; const C: usize; fn fait(&self, n: u32) -> Self::Sortie; fn defaut(&self) -> String {{ format!("{{:?}}{{}}", self.fait(3), Self::C) }} }}
impl T{k} for S{k} {{ type Sortie = (u32, E{k}); const C: usize = const_{k}({v % 20}) as usize; fn fait(&self, n: u32) -> Self::Sortie {{ {d} (self.a + n, if n > 2 {{ E{k}::Trois {{ x: n as i64 }} }} else {{ E{k}::Deux(1) }}) }} }}
pub const fn const_{k}(n: u64) -> u64 {{ if n < 2 {{ 1 }} else {{ const_{k}(n - 1) + n }} }} pub static ST{k}: [u64; {k % 5 + 1}] = [const_{k}(9); {k % 5 + 1}]; pub static LZ{k}: std::sync::LazyLock<String> = std::sync::LazyLock::new(|| gen{k}(4u8, |x| x + 1));
pub fn gen{k}<A: std::fmt::Debug + Clone, F: Fn(u32) -> u32>(a: A, f: F) -> String {{ let v: Vec<A> = vec![a.clone(); 2]; let s: u32 = (0..4).map(|i| f(i)).filter(|i| i % 2 == 0).sum(); format!("{{v:?}} {{s}} {v}") }}
pub fn opaque{k}(n: u32) -> impl Iterator<Item = u32> + Clone {{ (0..n).chain({k}..n + 9).map(move |x| x ^ n) }} pub async fn asynchrone{k}(n: u32) -> Result<S{k}, String> {{ let s = S{k} {{ a: n, ..Default::default() }}; if n > 9 {{ Err(s.defaut()) }} else {{ Ok(s) }} }}
pub fn objet{k}(n: u32) -> Box<dyn Fn(u32) -> String + Send> {{ let s = S{k} {{ a: n, b: vec!["x".into()], c: None }}; Box::new(move |x| format!("{{}} {{}} {{}}", s.defaut(), x, opaque{k}(x).count())) }}
'''
    if k and m == 'croise': t += f'pub fn aller{k}(n: u32) -> u32 {{ if n == 0 {{ 0 }} else {{ super::m{k - 1}::retour{k - 1}(n - 1) }} }}\n'
    t += f'pub fn retour{k}(n: u32) -> u32 {{ if n == 0 {{ 1 }} else {{ super::m{k}::gen{k}(n, |x| x).len() as u32 }} }}\n#[cfg(test)] mod essais {{ use super::*; #[test] fn un() {{ assert!(!objet{k}(2)(3).is_empty()); }} #[test] fn deux() {{ assert_eq!(opaque{k}(3).clone().count(), opaque{k}(3).count()); }} }}\n'
    if faute == 'type': t += f'pub fn faux{k}() -> u32 {{ "non" }}\n'
    elif faute == 'nom': t += f'pub fn faux{k}() {{ inconnu{k}(); }}\n'
    elif faute == 'emprunt': t += f'pub fn faux{k}() -> String {{ let s = String::new(); let t = s; drop(t); s }}\n'
    elif faute == 'cycle': t += f'pub const CY{k}: u32 = CZ{k} + 1; pub const CZ{k}: u32 = CY{k}; pub fn rec{k}() -> impl std::fmt::Debug {{ if true {{ return rec{k}(); }} rec{k}() }}\n'
    elif faute == 'eval': t += f'pub const EV{k}: u32 = [1u32, 2][{k} + 2]; pub static EW{k}: u32 = EV{k};\n'
    return t

def projet(H, racine, mode, n, m, caisses, faute):
    f = {'Cargo.toml': '[workspace]\nmembers = [' + ', '.join(f'"l{i}"' for i in range(caisses)) + ', "x", "y"]\nresolver = "2"\n[profile.release]\n' + MODES[mode][1]}
    for i in range(caisses):
        f[f'l{i}/Cargo.toml'] = f'[package]\nname = "l{i}"\nversion = "0.1.0"\nedition = "2024"\n[dependencies]\n' + ''.join(f'l{j} = {{ path = "../l{j}" }}\n' for j in range(i))
        dep = ''.join(f'pub fn bas{i}_{k}(x: u32) -> String {{ l{i-1}::m{k}::gen{k}(x as u16, |v| v * {i}) + &l{i-1}::m{k}::objet{k}(x)(2) }}\n' for k in range(n)) if i else ''
        f[f'l{i}/src/lib.rs'] = ''.join(f'pub mod m{k};\n' for k in range(n)) + dep
        for k in range(n): f[f'l{i}/src/m{k}.rs'] = module(random.Random(H.random()), k, m, faute if i == caisses - 1 and k == n // 2 else '')
    for p in 'xy':
        f[f'{p}/Cargo.toml'] = f'[package]\nname = "{p}"\nversion = "0.1.0"\nedition = "2024"\n[dependencies]\n' + ''.join(f'l{j} = {{ path = "../l{j}" }}\n' for j in range(caisses))
        f[f'{p}/src/main.rs'] = 'fn main() { ' + ' '.join(f'println!("{{}} {{}}", l{caisses-1}::m{k}::objet{k}({k})(1), *l{caisses-1}::m{k}::LZ{k});' for k in range(n)) + ' }'
    ecrit(racine, f); return f

def modifie(H, racine, f):
    for _ in range(H.choice([1, 1, 2, 4])):
        nom = H.choice([x for x in f if x.endswith('.rs')]); c = f[nom]; q = H.randrange(4)
        if q == 0: c = '// une ligne de plus\n' + c
        elif q == 1: c = re.sub(r'n > \d+', lambda _: f'n > {H.randrange(2, 99)}', c, count=1)
        elif q == 2: c += f'pub fn nouvelle{H.randrange(10**6)}(x: u32) -> String {{ format!("{{x}}") }}\n'
        else: c = c.replace('#[derive(Debug, Clone, PartialEq, Eq, Hash, Default, PartialOrd, Ord)]', '#[derive(Debug, Clone, PartialEq, Eq, Hash, Default, PartialOrd, Ord)] #[allow(dead_code)]', 1)
        f[nom] = c; ecrit(racine, {nom: c})

def etats(pg):
    "Calcul total du groupe, si tous ses fils dorment, et ses processus."
    t, dort, ps = 0, True, []
    for q in glob.glob('/proc/[0-9]*/stat'):
        try:
            d = open(q).read(); c = d.rsplit(')', 1)[1].split()
            if int(c[2]) != pg: continue
            t += sum(map(int, c[11:15])); p = os.path.dirname(q); ps.append((int(os.path.basename(p)), d[d.index('(') + 1:d.rindex(')')]))
            for x in glob.glob(p + '/task/*/stat'):
                if open(x).read().rsplit(')', 1)[1].split()[0] != 'S' and c[0] != 'Z': dort = False
        except (OSError, ValueError, IndexError): dort = False
    return t, dort, ps

INUTILE = re.compile(r'^(syscall|read|poll|__|start_thread|clone|std::sys|<std::sys|std::thread|<std::thread|std::sync|parking_lot|<parking_lot|core::|<core::|<alloc|alloc::|rustc_thread_pool::(sleep|registry|job|latch)|<rustc_thread_pool)')
def signe(pile):
    fils = re.split(r'^TID \d+:\n', pile, flags=re.M)[1:]; s = set()
    for x in fils:
        noms = [re.sub(r'::h[0-9a-f]{16}$|<[^<>]*>|\[[0-9a-f]+\]', '', l.split(None, 2)[2].strip()) for l in x.splitlines() if l.startswith('#') and len(l.split(None, 2)) > 2]
        if any('Sleep' in n and 'sleep' in n for n in noms) and not any('acquire_thread' in n for n in noms): continue
        u = [n for n in noms if not INUTILE.match(n)][:5]
        if u: s.add(' < '.join(re.sub(r'rustc_(query_impl|data_structures|thread_pool)::', '', n)[:80] for n in u))
    return sorted(s)

def bloque(reglages, ps):
    for pid, nom in ps:
        if not nom.startswith('rustc'): continue
        r = subprocess.run(['eu-stack', '-p', str(pid), '-n', '90'], capture_output=True, text=True, errors='replace'); pile = subprocess.run(['c++filt'], input=r.stdout, capture_output=True, text=True, errors='replace').stdout
        cmd = open(f'/proc/{pid}/cmdline').read().split('\0'); crate = cmd[cmd.index('--crate-name') + 1] if '--crate-name' in cmd else '?'
        s = signe(pile); cle = hash(tuple(s)) % 10**6
        with verrou:
            premier = cle not in signatures; signatures[cle] = signatures.get(cle, 0) + 1
            print(f'BLOQUÉ {crate} {reglages}', flush=True)
            if premier:
                os.makedirs(D + '/piles', exist_ok=True); n = f'{D}/piles/{os.path.basename(tc)}-{graine}-{len(signatures)}.txt'; open(n, 'w').write(str(reglages) + '\n' + ' '.join(cmd) + '\n' + pile); print('  piles :', n)
                for l in s: print('   ', l)
            sys.stdout.flush()

def ouvrier(o):
    H = random.Random(graine * 1000 + o); fin = time.time() + duree; tour = 0
    while time.time() < fin:
        tour += 1; mode = H.choice([m for m in MODES if filtre in m]); n, caisses = H.choice([(4, 4), (12, 5), (25, 1), (12, 2), (3, 7), (12, 5)]); faute = H.choice([''] * 7 + ['type', 'nom', 'emprunt', 'cycle', 'eval'])
        rep = f'{W}/{o}'; shutil.rmtree(rep, ignore_errors=True); f = projet(H, rep + '/src', mode, n, H.choice(['croise', '']), caisses, faute)
        for pas in range(H.choice([1, 1, 3, 4])):
            if time.time() > fin: break
            if pas: modifie(H, rep + '/src', f)
            j = H.choice([1, 2, 4, int(J), int(J), int(J)]); front = H.choice([None, None, None, 2, 4, 6, 16]); jetons = H.choice([None, None, None, None, 0, 1, 2])
            if H.random() < .4: j, front, jetons = int(J), None, None # comme chez l'utilisateur
            e = env(tc, CARGO_TARGET_DIR=rep + '/t', LD_PRELOAD=W + '/p.so'); fds = ()
            if front: e['RUSTC_JOBS_FRONTEND'] = str(front)
            if jetons is not None:
                a, b = os.pipe(); os.write(b, b'+' * jetons) if jetons else None; fds = (a, b); os.set_inheritable(a, True); os.set_inheritable(b, True); e['MAKEFLAGS'] = e['CARGO_MAKEFLAGS'] = f'-j{jetons + 1} --jobserver-auth={a},{b} --jobserver-fds={a},{b}'
            args = [*MODES[mode][0], '--workspace', '--offline'] + ([] if jetons is not None else ['-j', str(j)]); t0 = time.time()
            journal = open(rep + '/log', 'w'); p = subprocess.Popen(['nice', '-n', '19', TC[tc] + '/bin/cargo', *args], cwd=rep + '/src', env=e, stdout=journal, stderr=subprocess.STDOUT, process_group=0, pass_fds=fds)
            avant, calme, coince = -1, time.time(), False
            while p.poll() is None:
                time.sleep(.05 if time.time() - t0 < 3 else .5)
                if time.time() - t0 < 3: continue
                t, dort, ps = etats(p.pid)
                if t != avant or not dort: avant, calme = t, time.time()
                elif time.time() - calme > CALME:
                    coince = True; bloque(dict(mode=mode, pas=pas, j=j if jetons is None else None, front=front, jetons=jetons, modules=n, caisses=caisses, faute=faute, graine=graine, ouvrier=o, tour=tour), ps); os.killpg(p.pid, signal.SIGKILL); p.wait(); break
            rendus = None
            if jetons is not None:
                os.set_blocking(fds[0], False)
                try: rendus = len(os.read(fds[0], 99))
                except BlockingIOError: rendus = 0
                for x in fds: os.close(x)
            texte = open(rep + '/log', errors='replace').read(); cle = mode + (' +modif' if pas else ' froid')
            with verrou:
                c = compte.setdefault(cle, [0, 0, 0]); c[0] += 1; c[1] += coince; durees.append(time.time() - t0)
                if not coince:
                    if (p.returncode != 0) != bool(faute and mode): c[2] += 1; print(f'CODE {p.returncode} faute={faute!r} {mode} pas={pas} j={j} front={front} jetons={jetons} graine={graine} ouvrier={o} tour={tour}\n  ' + '\n  '.join([l for l in texte.splitlines() if 'error' in l or 'panicked' in l][:4]), flush=True)
                    if 'panicked at' in texte or 'internal compiler error' in texte: print(f'PLANTAGE {mode} {faute!r} graine={graine} ouvrier={o} tour={tour}\n  ' + '\n  '.join([l for l in texte.splitlines() if 'panicked' in l or 'internal' in l][:3]), flush=True)
                    if rendus is not None and rendus != jetons: print(f'JETONS {jetons} prêtés, {rendus} rendus, {mode} faute={faute!r} graine={graine} ouvrier={o} tour={tour}', flush=True)
            if coince: break
ts = [threading.Thread(target=ouvrier, args=(o,)) for o in range(ouvriers)]; [t.start() for t in ts]; [t.join() for t in ts]
for k in sorted(compte): print(f'{k:24} {compte[k][0]:4} builds, {compte[k][1]} bloqués, {compte[k][2]} codes inattendus')
print(f'{tc} graine {graine} : {sum(c[0] for c in compte.values())} builds, {sum(c[1] for c in compte.values())} bloqués, {len(signatures)} signatures, médiane {sorted(durees)[len(durees) // 2]:.1f} s'); shutil.rmtree(W); sys.exit(bool(signatures))
