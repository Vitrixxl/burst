"""Blocages, en dense : les commandes rustc que Cargo lance pour un petit projet, rejouées directement des centaines de fois, avec un jobserver de 0 à 5 jetons et 2 à 6 aides.
arguments : chaîne, secondes, graine, [modes séparés par des virgules], [ouvriers]. Premier blocage de chaque sorte : piles dans piles/."""
from outil import *
import random, signal, threading, shlex
tc, duree, graine = sys.argv[1], float(sys.argv[2]), int(sys.argv[3]); modes = (sys.argv[4] if len(sys.argv) > 4 else 'check,build,test,release,thin,fat').split(','); ouvriers = int(sys.argv[5]) if len(sys.argv) > 5 else 3
TC.setdefault(tc, tc if tc.startswith('/') else next(p for p in (D + '/tc/' + tc, R + '/tc/' + tc) if os.path.exists(p))); CALME = float(os.environ.get('CALME', '6')); JETONS = eval(os.environ.get('JETONS', '[0, 1, 2, 3, 4, 5, 5]')); FRONTS = eval(os.environ.get('FRONTS', '[2, 4, 6, 6, 6, 16]')); W = dossier(f't11-{os.path.basename(tc)}-{graine}')
exec(compile('MODES = ' + open(D + '/t9.py').read().split('def etats(pg)')[0].split('MODES = ', 1)[1], 't9', 'exec'), globals()) # module, projet, modifie
def etats(pid):
    t, dort = 0, True
    try:
        c = open(f'/proc/{pid}/stat').read().rsplit(')', 1)[1].split(); t = sum(map(int, c[11:15]))
        for x in glob.glob(f'/proc/{pid}/task/*/stat'):
            if open(x).read().rsplit(')', 1)[1].split()[0] != 'S': dort = False
        if open(f'/proc/{pid}/task/{pid}/children').read().strip(): dort = False # un éditeur de liens
    except (OSError, ValueError, IndexError): dort = False
    return t, dort
verrou = threading.Lock(); compte = {}; sauves = []; signatures = {}
open(W + '/p.c', 'w').write('#include <sys/prctl.h>\n__attribute__((constructor)) static void f(void) { prctl(PR_SET_PTRACER, PR_SET_PTRACER_ANY, 0, 0, 0); }\n'); subprocess.run(['cc', '-shared', '-fPIC', '-O1', '-o', W + '/p.so', W + '/p.c'], check=True)
def signature(pile):
    s = set()
    for x in re.split(r'^TID \d+:\n', pile, flags=re.M)[1:]:
        n = [l.split(None, 2)[2] for l in x.splitlines() if l.startswith('#') and len(l.split(None, 2)) > 2]
        if any('sleep' in y and 'Sleep' in y for y in n) and not any('acquire_thread' in y for y in n): continue
        u = [re.sub(r'<[^<>]*>|rustc_|::\{closure#\d+\}', '', y)[:70] for y in n if re.search(r'rustc_(?!thread_pool|driver|span::create)|lock_slow|acquire_thread', y)][:5]
        if u: s.add(' < '.join(u))
    return sorted(s)
# les commandes de chaque mode
H0 = random.Random(graine); commandes = []
for mode in modes:
    for n, caisses in ((12, 5), (25, 2)):
        rep = f'{W}/{mode}-{n}'; f = projet(random.Random(H0.random()), rep + '/src', mode, n, 'croise', caisses, '')
        if mode == 'thin' and n == 12: # le projet de t8, où le blocage connu a été vu
            shutil.rmtree(rep); f = {'Cargo.toml': '[workspace]\nmembers = [' + ', '.join(f'"l{i}"' for i in range(5)) + ', "x"]\nresolver = "2"\n[profile.release]\nlto = "thin"\n'}
            for i in range(5):
                f[f'l{i}/Cargo.toml'] = f'[package]\nname = "l{i}"\nversion = "0.1.0"\nedition = "2024"\n[dependencies]\n' + ''.join(f'l{j} = {{ path = "../l{j}" }}\n' for j in range(i))
                f[f'l{i}/src/lib.rs'] = 'use std::collections::BTreeMap;\n' + ''.join(f'pub fn f{k}(x: u32) -> String {{ let mut m = BTreeMap::new(); m.insert(x, format!("{{x}}-{{:?}}", vec![{k}u8])); ' + (f'm.insert(x + 1, l{i-1}::f{k}(x)); ' if i else '') + f'let _h: std::collections::HashMap<u32, Vec<String>> = Default::default(); format!("{{m:?}}{{}}", g{k}(x)) }} fn g{k}(x: u32) -> u64 {{ (0..x as u64 % 9).map(|a| a ^ {k}).sum() }}\npub static T{k}: [fn(u32) -> String; 1] = [f{k}];\n' for k in range(12))
            f['x/Cargo.toml'] = '[package]\nname = "x"\nversion = "0.1.0"\nedition = "2024"\n[dependencies]\n' + ''.join(f'l{j} = {{ path = "../l{j}" }}\n' for j in range(5)); f['x/src/main.rs'] = 'fn main() { ' + ' '.join(f'println!("{{}}", l4::f{k}({k}));' for k in range(12)) + ' }'; ecrit(rep + '/src', f)
        r = subprocess.run([TC[tc] + '/bin/cargo', *MODES[mode][0], '--workspace', '--offline', '-j', J, '-vv'], cwd=rep + '/src', env=env(tc, CARGO_TARGET_DIR=rep + '/t'), capture_output=True, text=True)
        assert r.returncode == 0, r.stderr[-2000:]
        for l in re.findall(r'Running `(.*)`$', r.stderr, flags=re.M):
            m = shlex.split(l); k = next(i for i, x in enumerate(m) if x.endswith('/rustc')); commandes.append((mode, rep + '/src', dict(x.split('=', 1) for x in m[:k]), m[k:], f))
if os.environ.get('CRATES'): commandes = [x for x in commandes if x[3][x[3].index('--crate-name') + 1] in os.environ['CRATES'].split(',') and '-12/' in x[1]]
print(len(commandes), 'commandes', flush=True)
def un(H, o, tour):
    mode, cwd, e, m, f = H.choice(commandes); m = list(m); nom = m[m.index('--crate-name') + 1]; d = f'{W}/o{o}'; shutil.rmtree(d, ignore_errors=True); os.makedirs(d + '/o'); m[m.index('--out-dir') + 1] = d + '/o'
    inc = [i for i, x in enumerate(m) if x.startswith('incremental=')]; fois = 1
    for i in inc: m[i] = f'incremental={d}/inc'; fois = H.choice([1, 2, 3, 4])
    if fois > 1: f = {k: v for k, v in f.items() if k.startswith(nom + '/')}; ecrit(d + '/src', f); cwd = d + '/src'
    jetons, front = H.choice(JETONS), H.choice(FRONTS); e = {**env(tc), **e, 'RUSTC_JOBS_FRONTEND': str(front), 'LD_PRELOAD': W + '/p.so', 'RUSTC_HELD_LOG': W + '/verrous', 'RUSTC_SHOW_PATIENCE': '1'}; e.pop('RUSTC_MODULE_CACHE', None); e.pop('RUSTC_INTERFACE_USES', None)
    for passe in range(fois):
        faute = ''
        if passe: modifie(H, cwd, f)
        if fois > 1:
            p = nom + '/src/' + ('main.rs' if nom in 'xy' else 'lib.rs'); faute = H.choice([''] * 4 + ['pub fn faux_type() -> u32 { "non" }', 'pub fn faux_emprunt() -> String { let s = String::new(); let t = s; drop(t); s }', 'pub const EV: u32 = [1u32, 2][7];']); ecrit(cwd, {p: f[p] + '\n' + faute + '\n'})
        a, b = os.pipe(); os.set_inheritable(a, True); os.set_inheritable(b, True)
        if jetons: os.write(b, b'+' * jetons)
        e['CARGO_MAKEFLAGS'] = f'-j{jetons + 1} --jobserver-auth={a},{b} --jobserver-fds={a},{b}'; t0 = time.time()
        p = subprocess.Popen(['nice', '-n', '19', *m], cwd=cwd, env=e, stdout=subprocess.DEVNULL, stderr=open(d + '/log', 'w'), pass_fds=(a, b), process_group=0); avant, calme, coince = -1, time.time(), False
        while p.poll() is None:
            if time.time() - t0 < 4:
                try: p.wait(4); break
                except subprocess.TimeoutExpired: pass
            time.sleep(.3); t, dort = etats(p.pid)
            if t != avant or not dort: avant, calme = t, time.time()
            elif time.time() - calme > CALME:
                coince = True; r = subprocess.run(['eu-stack', '-p', str(p.pid), '-n', '90'], capture_output=True, text=True, errors='replace'); pile = subprocess.run(['c++filt'], input=r.stdout, capture_output=True, text=True, errors='replace').stdout; s = signature(pile)
                with verrou:
                    cle = tuple(sorted({x.split(' < ')[-1] if 'acquire' not in x else x for x in s}))[:3]; premier = cle not in signatures; signatures[cle] = signatures.get(cle, 0) + 1
                    print(f'BLOQUÉ {mode} {nom} jetons={jetons} front={front} passe={passe} graine={graine}', flush=True)
                    if premier:
                        os.makedirs(D + '/piles', exist_ok=True); f = f'{D}/piles/t11-{os.path.basename(tc)}-{graine}-{len(signatures)}.txt'; open(f, 'w').write(' '.join(m) + '\n' + pile); print('  piles', f); [print('   ', x[:400]) for x in s]
                os.killpg(p.pid, signal.SIGKILL); p.wait()
        os.set_blocking(a, False)
        try: rendus = len(os.read(a, 99))
        except BlockingIOError: rendus = 0
        os.close(a); os.close(b)
        with verrou:
            if (texte := open(d + '/log', errors='replace').read()).splitlines().count('patience'): sauves.append(time.time() - t0); print(f'PATIENCE {mode} {nom} jetons={jetons} front={front} : {texte.splitlines().count("patience")} fil(s), fini en {time.time() - t0:.1f} s, code {p.returncode}', flush=True)
            c = compte.setdefault((mode, ('modifié' if passe else 'froid') + (' erreur' if faute else '')), [0, 0]); c[0] += 1; c[1] += coince
            if not coince and (p.returncode != 0) != bool(faute): print(f'CODE {p.returncode} {mode} {nom} jetons={jetons} front={front}', open(d + '/log', errors='replace').read()[-300:], flush=True)
            if not coince and rendus != jetons: print(f'JETONS {jetons} prêtés, {rendus} rendus : {mode} {nom} front={front}', flush=True)
        if coince: return
def ouvrier(o):
    H = random.Random(graine * 100 + o); fin = time.time() + duree; n = 0
    while time.time() < fin: n += 1; un(H, o, n)
ts = [threading.Thread(target=ouvrier, args=(o,)) for o in range(ouvriers)]; [t.start() for t in ts]; [t.join() for t in ts]
for k in sorted(compte): print(f'{k[0]:10} {k[1]:15} {compte[k][0]:5} rustc, {compte[k][1]} bloqués')
V = {}
for l in open(W + '/verrous', errors='replace') if os.path.exists(W + '/verrous') else ():
    q = l.rstrip('\n').split('\t')
    if len(q) > 3: v = V.setdefault((q[0], q[2]), [0, set(), q[3]]); v[0] += 1; v[1].add(q[1])
for (a, b), (n, q, pile) in sorted(V.items(), key=lambda x: -x[1][0]): print(f'VERROU {n} {a} {b} : {sorted(q)[:8]}\n    {pile[:600]}')
print(f'{tc} graine {graine} : {sum(c[0] for c in compte.values())} rustc, {sum(c[1] for c in compte.values())} bloqués, {len(signatures)} sortes, {len(sauves)} sauvés par la patience'); shutil.rmtree(W)
