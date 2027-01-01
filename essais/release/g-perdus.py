"""Chaque fichier d'une session incrémentale effacé, vidé, coupé ou abîmé, un par un, puis une dépendance qui change : le programme doit être celui d'un build à froid, et aucun message.
arguments : chaîne, debug|release|check, [part i/n], [filtre de fichier]. Trois crates, bas <- mil <- app, et trois suites de modifications. Le fichier est touché dans la session de mil, puis dans celle d'app.
Le témoin : les mêmes étapes sans rien toucher. Un écart est un programme dont la sortie, les lignes de panique comprises, n'est pas celle d'un build à froid.
Un bit changé dans un gros fichier que seule sa taille protège est compté à part (« limite ») : en debug le graphe, les résultats et les objets, comme avec l'officiel ; partout les métadonnées."""
import collections, glob, os, queue, re, shutil, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
tc, mode = sys.argv[1:3]; part = sys.argv[3] if len(sys.argv) > 3 else '0/1'; filtre = sys.argv[4] if len(sys.argv) > 4 else ''; R = os.path.expanduser('~/.cache/rustc-rapide'); P = R + '/graphe'
B = tc if tc.startswith('/') else next(p for p in (f'{P}/tc/{tc}', f'{R}/tc/{tc}') if os.path.exists(p + '/bin/rustc')); W = f'{P}/target/perdus-{os.path.basename(tc)}-{mode}-{part.replace("/", "-")}'; shutil.rmtree(W, ignore_errors=True); os.makedirs(W)
def sources(v):
    # v : corps de bas, forme de mil, ligne en plus dans mil, forme d'app
    bas = f'''#[inline] pub fn i(x: u64) -> u64 {{ x + {v["i"]} }}
pub fn g<T: Into<u64>>(t: T) -> u64 {{ t.into() * {v["g"]} }}
pub const fn c(x: u64) -> u64 {{ x ^ {v["c"]} }}
pub const TAILLE: usize = {v["taille"]} + 2;
pub struct S {{ pub a: u64, pub b: [u8; TAILLE] }}
pub struct R {{ pub a: {"u64" if v["champ"] == 1 else "u8"}, pub b: u8 }}
#[macro_export] macro_rules! m {{ ($x:expr) => {{ $x + {v["macro"]}00 }} }}
pub trait T {{ const N: u64 = {v["assoc"]}; fn t(&self) -> u64 {{ Self::N * {v["defaut"]} }} }}
'''
    mil = '\n' * v["ligne"] + f'''// un commentaire{" plus long" * (v["texte"] % 3)}
pub mod u;
pub struct M; impl bas::T for M {{}}
#[inline] pub fn panique(x: u64) -> u64 {{ if x == 99 {{ panic!("mil") }} x }}
#[inline] pub fn ou() -> u32 {{ std::panic::Location::caller().line() * 1000 + line!() }}
#[inline(never)] pub fn de_plus(x: u64) -> u64 {{ x + {v["mil"]} }}
'''
    u = '#[inline(never)] pub fn f(x: u64) -> u64 { use bas::T; bas::i(x) + bas::g(x as u32) + const { bas::c(5) } + bas::m!(x) + crate::M.t() + std::mem::size_of::<bas::S>() as u64 + std::mem::align_of::<bas::R>() as u64 }\n'
    app = f'''mod u;
fn main() {{ let x = std::env::args().count() as u64; println!("{{}} {{}} {{}} {{}} {{}}", mil::u::f(x), u::f(x), mil::ou(), mil::de_plus(x), {v["app"]});
    let r = std::panic::catch_unwind(|| mil::panique(98 + std::env::args().count() as u64)); println!("{{}}", r.is_err()); }}
'''
    return {'bas/src/lib.rs': bas, 'mil/src/lib.rs': mil, 'mil/src/u.rs': u, 'app/src/main.rs': app, 'app/src/u.rs': u.replace('crate::M', 'mil::M')}
CARGO = {'Cargo.toml': '[workspace]\nmembers = ["bas", "mil", "app"]\nresolver = "2"\n[profile.release]\ncodegen-units = 16\n', **{f'{n}/Cargo.toml': f'[package]\nname = "{n}"\nversion = "0.1.0"\nedition = "2024"\n[dependencies]\n' + ''.join(f'{d} = {{ path = "../{d}" }}\n' for d in D) for n, D in (('bas', ()), ('mil', ('bas',)), ('app', ('bas', 'mil')))}}
def ecrit(d, f):
    for n, c in f.items():
        p = os.path.join(d, n); os.makedirs(os.path.dirname(p), exist_ok=True)
        if not os.path.exists(p) or open(p).read() != c: open(p, 'w').write(c)
def construit(d, cible):
    e = {k: v for k, v in os.environ.items() if not k.startswith(('CARGO', 'RUST'))} | {'RUSTC': B + '/bin/rustc', 'CARGO_BUILD_RUSTC_WRAPPER': '', 'CARGO_TARGET_DIR': cible, 'CARGO_MAGASIN': '0', 'CARGO_SEMIS': '0', 'CARGO_TERM_COLOR': 'never', 'RUSTFLAGS': '-Clinker-features=-lld', 'XDG_CACHE_HOME': d + '/xdg', 'RUSTC_GRAPH_FREE': '100'}
    p = subprocess.run([B + '/bin/cargo', 'build', '--offline', '-j', '2', *(['--release'] if mode == 'release' else [])], cwd=d + '/src', env=e, capture_output=True, text=True)
    dit = [l for l in p.stderr.splitlines() if not re.match(r'\s*(Compiling|Finished|Locking|Adding|Blocking|Fresh|Dirty)', l) and l.strip()]
    if p.returncode: return 'ÉCHEC', dit
    q = subprocess.run([f'{cible}/{"release" if mode == "release" else "debug"}/app'], capture_output=True, text=True); return re.sub(r"thread 'main' \(\d+\)", "thread 'main'", q.stdout + q.stderr), dit
def sessions(cible, crate):
    return sorted(x for x in glob.glob(f'{cible}/**/{crate}-*/s-*/*', recursive=True) if os.path.isfile(x) and '-working' not in x)
CHOSES = ['i', 'g', 'c', 'taille', 'champ', 'macro', 'assoc', 'defaut'] # de bas, changées une à la fois : tout à la fois, Cargo recompile quoi qu'il en soit
BASE = dict(mil=1, ligne=0, texte=0, app=1, **dict.fromkeys(CHOSES, 1))
# ce qui change juste après la perte, puis ce qui change dans la dépendance
SUITES = {**{f'bas::{c}': ({'mil': 2, 'app': 2}, {c: 9}) for c in CHOSES}, 'ligne dans mil': ({'ligne': 1, 'app': 2}, {'i': 9}), 'commentaire dans mil': ({'texte': 1}, {'ligne': 2, 'texte': 2})}
DEGATS = {'effacé': lambda p: os.unlink(p), 'vidé': lambda p: open(p, 'wb').close(), 'coupé': lambda p: os.truncate(p, max(0, os.path.getsize(p) // 2)), 'un octet en moins': lambda p: os.truncate(p, max(0, os.path.getsize(p) - 1)), 'abîmé': lambda p: remplace(p, lambda b: b[:len(b) // 2] + bytes([b[len(b) // 2] ^ 4]) + b[len(b) // 2 + 1:] if b else b'x')}
def remplace(p, f): b = f(open(p, 'rb').read()); os.unlink(p); open(p, 'wb').write(b) # un autre fichier : des liens durs mènent au même
refs = {}
def reference(k, v):
    c = tuple(v.items())
    if c not in refs: d = f'{W}/ref-{k}'; shutil.rmtree(d, ignore_errors=True); ecrit(d + '/src', CARGO | sources(v)); refs[c] = construit(d, d + '/t'); shutil.rmtree(d)
    return refs[c]
# Un dossier fixe par ouvrier, remis à l'état du modèle avant chaque cas : ailleurs, Cargo recompilerait tout et l'ancienne session ne servirait pas
J = int(os.environ.get('J', '3')); libres = queue.Queue()
def modele(k):
    d = f'{W}/o{k}'; r = None
    for v in (BASE, BASE | {'mil': 5, 'app': 5}, BASE): ecrit(d + '/src', CARGO | sources(v)); r = construit(d, d + '/t'); assert r[0] != 'ÉCHEC', r
    subprocess.run(['cp', '-a', '--reflink=auto', d, d + '-modele'], check=True); libres.put(d); return d
def cas(x):
    d = libres.get()
    try: return un(x, d)
    finally: libres.put(d)
def un(x, d):
    n, suite, crate, nom, degat = x; shutil.rmtree(d); subprocess.run(['cp', '-a', '--reflink=auto', d + '-modele', d], check=True); t = d + '/t'; v = dict(BASE); r = []
    if nom:
        f = [p for p in sessions(t, crate) if generique(p) == nom]
        if not f: return x, ['absent'], 0
        for p in f: DEGATS[degat](p)
    for quoi, change in zip(('juste après', 'dépendance changée'), SUITES[suite]):
        v |= change; ecrit(d + '/src', sources(v)); a, dit = construit(d, t); b, _ = reference(0, v) if tuple(v.items()) in refs else (None, 0)
        if a != b: r.append(f'{quoi} : {"build en échec : " + " ".join(dit)[:300] if a == "ÉCHEC" else "PROGRAMME FAUX " + " | ".join(l for l in a.splitlines() if l not in b.splitlines())[:160]}')
        elif dit: r.append(f'{quoi} : message {" ".join(dit)[:200]}')
        if a == 'ÉCHEC': break
    return x, r, 1
def generique(p): n = os.path.basename(p); return n if not re.search(r'\.(o|unit|bc|pre-lto\.bc|dwo)$', n) else '*' + n[n.index('.'):] if n[0] != '.' else n
i, n = map(int, part.split('/')); M = [modele(k) for k in range(J)][0]
for s in SUITES.values():
    v = dict(BASE)
    for c in s: v |= c; reference(0, v)
noms = [(c, g) for c in ('mil', 'app') for g in sorted({generique(p) for p in sessions(M + '/t', c)})]
L = [(s, c, g, d) for s in SUITES for c, g in noms if filtre in g for d in DEGATS if d in ('effacé', 'coupé', 'abîmé') or s in ('bas::i', 'commentaire dans mil')] + [(s, 'mil', None, None) for s in SUITES]; L = [(k, *x) for k, x in enumerate(L)][i::n]
LIMITE = {'metadata.rmeta'} | ({'dep-graph.bin', 'dep-graph-base.bin', 'query-cache.bin', 'query-cache-base.bin', '*.o'} if mode != 'release' else set())
C = collections.Counter(); E = collections.defaultdict(list)
with ThreadPoolExecutor(J) as x:
    for (k, s, c, g, d), r, fait in x.map(cas, L):
        C['cas'] += fait
        if r and d == 'abîmé' and g in LIMITE: C['limite'] += 1; continue
        C['faux'] += any('FAUX' in y for y in r); C['échecs'] += any('échec' in y for y in r); C['messages'] += any('message' in y for y in r)
        if r and fait: E[(c, g, d)].append((s, r))
for (c, g, d), l in sorted(E.items(), key=str): print(f'{c} {g} {d} : {len(l)} suites sur {len(SUITES)} ; {l[0][0]} : {" ; ".join(l[0][1])}')
print(f'{os.path.basename(tc)} {mode} {part} : {dict(C)}, {len(E)} sortes différentes ; fichiers {sorted({g for _, g in noms})}'); shutil.rmtree(W); sys.exit(bool(E))
