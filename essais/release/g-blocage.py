"""Blocages à travers le graphe de `--release` : des centaines de petits rustc, à froid puis après des modifications, avec le jobserver de -j2, -j4 et -j12.
arguments : chaîne, secondes, graine, [ouvriers=2], [cargo|rustc=rustc]
rustc : les commandes de Cargo rejouées directement, avec notre jobserver (tuyau ou fifo). cargo : des builds entiers.
Un blocage : plus aucun calcul pendant CALME secondes, tous les fils endormis. Une histoire sur trois est aussi comparée à un build à froid, à l'octet près."""
import glob, hashlib, os, random, re, shlex, shutil, signal, subprocess, sys, tempfile, threading, time
tc, duree, graine = os.path.expanduser(sys.argv[1]), float(sys.argv[2]), int(sys.argv[3]); ouvriers = int(sys.argv[4]) if len(sys.argv) > 4 else 2; quoi = sys.argv[5] if len(sys.argv) > 5 else 'rustc'
R = os.path.expanduser('~/.cache/rustc-rapide'); P = R + '/graphe'; tc = tc if tc.startswith('/') else P + '/tc/' + tc; CALME = float(os.environ.get('CALME', '12')); LTO = os.environ.get('LTO', '')
W = f'{P}/target/blocage-{os.path.basename(tc)}-{graine}'; shutil.rmtree(W, ignore_errors=True); os.makedirs(W)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import g_projets; from g_projets import projet, modifie, ecrit
g_projets.MODES = {'release': (['build', '--release'], f'lto = "{LTO}"\n' if LTO else '')}
open(W + '/p.c', 'w').write('#include <sys/prctl.h>\n__attribute__((constructor)) static void f(void) { prctl(PR_SET_PTRACER, PR_SET_PTRACER_ANY, 0, 0, 0); }\n'); subprocess.run(['cc', '-shared', '-fPIC', '-O1', '-o', W + '/p.so', W + '/p.c'], check=True)

def base(d):
    e = {k: v for k, v in os.environ.items() if not k.startswith(('CARGO_', 'RUST', 'MAKE'))}
    e.update(RUSTC=tc + '/bin/rustc', CARGO_BUILD_RUSTC_WRAPPER='', CARGO_MAGASIN='0', CARGO_SEMIS='0', CARGO_TERM_COLOR='never', CARGO_RELEASE_GRAPH='1', RUSTFLAGS='-Clinker-features=-lld', LC_ALL='C', XDG_CACHE_HOME=W + '/xdg', LD_PRELOAD=W + '/p.so', RUSTC_MODULE_CACHE_LOG=d + '/journal')
    if 'HELD' in os.environ: e['RUSTC_HELD_LOG'] = W + '/verrous'
    return e

def huit(n=5, dyl=False): # le projet de t8.py, où le blocage connu a été vu, sans LTO
    f = {'Cargo.toml': '[workspace]\nmembers = [' + ', '.join(f'"l{i}"' for i in range(n)) + ', "x"]\nresolver = "2"\n[profile.release]\n' + g_projets.MODES['release'][1]}
    for i in range(n):
        f[f'l{i}/Cargo.toml'] = f'[package]\nname = "l{i}"\nversion = "0.1.0"\nedition = "2024"\n[dependencies]\n' + ''.join(f'l{j} = {{ path = "../l{j}" }}\n' for j in range(i))
        f[f'l{i}/src/lib.rs'] = 'use std::collections::BTreeMap;\n' + ''.join(f'pub fn f{k}(x: u32) -> String {{ let mut m = BTreeMap::new(); m.insert(x, format!("{{x}}-{{:?}}", vec![{k}u8])); ' + (f'm.insert(x + 1, l{i-1}::f{k}(x)); ' if i else '') + 'if x > 7 { m.insert(3, String::new()); } format!("{m:?}") }\n' for k in range(12))
    if dyl: f['l0/Cargo.toml'] += '[lib]\ncrate-type = ["dylib", "rlib"]\n'
    f['x/Cargo.toml'] = '[package]\nname = "x"\nversion = "0.1.0"\nedition = "2024"\n[dependencies]\n' + ''.join(f'l{j} = {{ path = "../l{j}" }}\n' for j in range(n))
    f['x/src/main.rs'] = 'fn main() { ' + ' '.join(f'println!("{{}}", l{n-1}::f{k}({k}));' for k in range(12)) + ' }'
    return f

def etats(pg):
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

verrou = threading.Lock(); compte = {}; bloques = [0]; ecarts = [0, 0]; repris = [0, 0]; codes = [0]
def suit(p, quoi):
    "Attend la fin de ce groupe de processus. Rend vrai s'il est bloqué, après en avoir gardé les piles."
    avant, calme, debut = -1, time.time(), time.time()
    while True:
        try: p.wait(3 if time.time() - debut < 3 else .4); return False
        except subprocess.TimeoutExpired: pass
        t, dort, ps = etats(p.pid)
        if t != avant or not dort: avant, calme = t, time.time()
        elif time.time() - calme > CALME:
            with verrou:
                bloques[0] += 1; os.makedirs(P + '/piles', exist_ok=True); n = f'{P}/piles/{os.path.basename(tc)}-{graine}-{bloques[0]}.txt'; print('BLOQUÉ', quoi, n, flush=True)
                with open(n, 'w') as s:
                    for pid, nom in ps:
                        if nom.startswith('rustc'): s.write(subprocess.run(f'tr "\\0" " " < /proc/{pid}/cmdline; echo; eu-stack -p {pid} -n 90 | c++filt', shell=True, capture_output=True, text=True, errors='replace').stdout)
            os.killpg(p.pid, signal.SIGKILL); p.wait(); return True

def note(cle, journal):
    c = open(journal).read() if os.path.exists(journal) else ''
    with verrou: compte[cle] = compte.get(cle, 0) + 1; repris[0] += c.count('graph\tfound'); repris[1] += c.count('\toptimized') + c.count('optimized\t')
def membres(p): # les octets des métadonnées d'une .rlib dépendent des builds d'avant (docs/ETAT.md) : elles ne vont pas dans les programmes
    b = open(p, 'rb').read(); h = hashlib.sha256()
    if not p.endswith('.rlib'): return hashlib.sha256(b).hexdigest()
    i = 8
    while i < len(b):
        n, t = b[i:i + 16], int(b[i + 48:i + 58]); c = b[i + 60:i + 60 + t]; i += 60 + t + t % 2
        if not n.startswith((b'lib.rmeta', b'/ ', b'/SYM64')): h.update(n + c)
    return h.hexdigest()
def empreinte(d):
    return {os.path.relpath(p, d): membres(p) for p in sorted(glob.glob(d + '/**', recursive=True)) if os.path.isfile(p) and re.search(r'\.(rlib|so|a)$|/x-[0-9a-f]+$|/[xy]$', p)}

# les commandes de rustc que Cargo lance
def commandes():
    H = random.Random(graine); cs = []
    for i, f in enumerate([huit(), None, None, huit(dyl=True)]):
        rep = f'{W}/modele{i}'
        if f is None: f = projet(random.Random(H.random()), rep + '/src', 'release', *((12, 'croise', 4) if i == 1 else (25, '', 2)), '')
        else: ecrit(rep + '/src', f)
        os.makedirs(rep + '/t'); r = subprocess.run([tc + '/bin/cargo', 'build', '--release', '--workspace', '--offline', '-j', '4', '-vv'], cwd=rep + '/src', env={**base(rep), 'CARGO_TARGET_DIR': rep + '/t'}, capture_output=True, text=True)
        assert r.returncode == 0, r.stderr[-3000:]
        for l in re.findall(r'Running `(.*)`$', r.stderr, flags=re.M):
            m = shlex.split(l); k = next(i for i, x in enumerate(m) if x.endswith('/rustc')); e = dict(x.split('=', 1) for x in m[:k]); assert LTO or 'RUSTC_RELEASE_GRAPH' in e, l[:400]; cs.extend([(rep, e, m[k:], f)] * (i < 3 or 'dylib' in m))
    return cs

def rustc(H, o, tour, cs):
    rep, e0, m, f = H.choice(cs); m = list(m); nom = m[m.index('--crate-name') + 1]; d = f'{W}/o{o}'; shutil.rmtree(d, ignore_errors=True); os.makedirs(d + '/o'); m[m.index('--out-dir') + 1] = d + '/o'
    f = {k: v for k, v in f.items() if k.startswith(nom + '/')}; src = d + '/src'; ecrit(src, f); e = {**e0, **base(d), 'RUSTC_MODULE_CACHE': d + '/cache', 'RUSTC_RELEASE_GRAPH': '1'}
    if LTO: e.pop('RUSTC_RELEASE_GRAPH')
    passes = H.choice([1, 2, 3, 5]); tuyau = H.random() < .6
    def lance(cle, sortie=None):
        jetons = H.choice([1, 3, 3, 11, 11]); front = H.choice([1, 2, 4, 6, 6, 6, 8]); ou = f'{cle} {nom} -j{jetons + 1} aides={front} {"tuyau" if tuyau else "fifo"} graine={graine} ouvrier={o} tour={tour}'
        if tuyau: a, b = os.pipe(); auth = f'{a},{b}'; fds = (a, b); [os.set_inheritable(x, True) for x in fds]
        else: q = f'{d}/fifo'; os.path.exists(q) or os.mkfifo(q); a = os.open(q, os.O_RDWR); b = a; auth = 'fifo:' + q; fds = ()
        os.write(b, b'+' * jetons); env = {**e, 'RUSTC_JOBS_FRONTEND': str(front), 'CARGO_MAKEFLAGS': f'-j{jetons + 1} --jobserver-auth={auth}' + (f' --jobserver-fds={auth}' if tuyau else '')}
        if os.path.exists(d + '/journal'): os.remove(d + '/journal')
        p = subprocess.Popen(m, cwd=src, env=env, stdout=subprocess.DEVNULL, stderr=open(d + '/log', 'w'), pass_fds=fds, process_group=0); coince = suit(p, ou)
        os.set_blocking(a, False)
        try: rendus = len(os.read(a, 99))
        except BlockingIOError: rendus = 0
        for x in {a, b}: os.close(x)
        note(('rustc', cle, jetons + 1), d + '/journal')
        if not coince and p.returncode:
            with verrou: codes[0] += 1; print('CODE', p.returncode, ou, '\n  ' + '\n  '.join(l for l in open(d + '/log', errors='replace').read().splitlines() if re.search('error|panicked|internal', l))[:900], flush=True)
        if not coince and rendus != jetons: codes[0] += 1; print('JETONS', jetons, 'prêtés,', rendus, 'rendus', ou, flush=True)
        return not coince and p.returncode == 0
    for passe in range(passes):
        if passe: modifie(H, src, f)
        if not lance('modifié' if passe else 'froid'): return
    if passes > 1 and H.random() < .4:
        a = empreinte(d + '/o'); shutil.rmtree(d + '/o'); shutil.rmtree(d + '/cache'); os.makedirs(d + '/o')
        if not lance('froid'): return
        b = empreinte(d + '/o')
        with verrou:
            ecarts[0] += 1
            if a != b or not a: ecarts[1] += 1; print('ÉCART', nom, [k for k in a if a[k] != b.get(k)], f'graine={graine} ouvrier={o} tour={tour}', flush=True)

def cargo(H, o, tour, _):
    d = f'{W}/o{o}'; shutil.rmtree(d, ignore_errors=True); src = d + '/src'; f = huit(dyl=H.random() < .3) if H.random() < .5 else None
    if f: ecrit(src, f)
    else: f = projet(H, src, 'release', *H.choice([(4, 4), (12, 3), (3, 7)])[:1], H.choice(['croise', '']), H.choice([2, 4, 6]), '')
    passes = H.choice([1, 2, 3, 5]); j = H.choice([2, 4, 12, 12])
    def lance(cle):
        front = H.choice([None, None, 4, 6]); e = {**base(d), 'CARGO_TARGET_DIR': d + '/t'}; ou = f'{cle} -j{j} aides={front} graine={graine} ouvrier={o} tour={tour}'
        if front: e['RUSTC_JOBS_FRONTEND'] = str(front)
        if os.path.exists(d + '/journal'): os.remove(d + '/journal')
        p = subprocess.Popen([tc + '/bin/cargo', 'build', '--release', '--workspace', '--offline', '-j', str(j)], cwd=src, env=e, stdout=subprocess.DEVNULL, stderr=open(d + '/log', 'w'), process_group=0); coince = suit(p, ou); note(('cargo', cle, j), d + '/journal')
        if not coince and p.returncode:
            with verrou: codes[0] += 1; print('CODE', p.returncode, ou, open(d + '/log', errors='replace').read()[-900:], flush=True)
        return not coince and p.returncode == 0
    for passe in range(passes):
        if passe: modifie(H, src, f)
        if not lance('modifié' if passe else 'froid'): return
    if passes > 1 and H.random() < .3:
        a = empreinte(d + '/t/release'); shutil.rmtree(d + '/t')
        if not lance('froid'): return
        b = empreinte(d + '/t/release')
        with verrou:
            ecarts[0] += 1
            if a != b or not a: ecarts[1] += 1; print('ÉCART', [k for k in a if a[k] != b.get(k)], f'graine={graine} ouvrier={o} tour={tour}', flush=True)

cs = commandes() if quoi == 'rustc' else None
def ouvrier(o):
    H = random.Random(graine * 100 + o); fin = time.time() + duree; n = 0
    while time.time() < fin: n += 1; (rustc if quoi == 'rustc' else cargo)(H, o, n, cs)
ts = [threading.Thread(target=ouvrier, args=(o,)) for o in range(ouvriers)]; [t.start() for t in ts]; [t.join() for t in ts]
for k in sorted(compte): print(*k[:2], f'-j{k[2]}', compte[k])
if os.path.exists(W + '/verrous'):
    V = {}
    for l in open(W + '/verrous', errors='replace'):
        q = l.rstrip('\n').split('\t')
        if len(q) > 3: v = V.setdefault((q[0], q[2]), [0, set(), q[3]]); v[0] += 1; v[1].add(q[1])
    for (a, b), (n, q, pile) in sorted(V.items(), key=lambda x: -x[1][0]): print(f'VERROU {n} {a} {b} : {sorted(q)[:8]}\n    {pile[:700]}')
print(f'{os.path.basename(tc)} {quoi} graine {graine} : {sum(compte.values())} builds, {bloques[0]} bloqués, {codes[0]} codes ou jetons faux, {ecarts[0]} histoires comparées à froid, {ecarts[1]} écarts, {repris[0]} unités reprises'); shutil.rmtree(W, ignore_errors=True)
sys.exit(bool(bloques[0] or codes[0] or ecarts[1] or not repris[0] and not LTO))
