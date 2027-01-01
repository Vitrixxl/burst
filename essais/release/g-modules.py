"""Une crate qui passe d'une unité de code à plusieurs, et l'inverse : avec une seule, il n'y a pas de ThinLTO, et le cache garde un objet au lieu de bitcode.
arguments : chaîne, histoires, graine. Après chaque modification, bibliothèque et programme doivent être ceux d'un build à froid avec le graphe, et sans lui, à l'octet près (hors métadonnées)."""
import collections, hashlib, os, random, shutil, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
tc, n, graine = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]); P = os.path.expanduser('~/.cache/rustc-rapide/graphe'); B = tc if tc.startswith('/') else f'{P}/tc/{tc}'; W = f'{P}/target/modules-{os.path.basename(tc)}-{graine}'; shutil.rmtree(W, ignore_errors=True); os.makedirs(W)
def module(k, g, v): # g fonctions, v change un corps
    return f'pub mod m{k} {{\n    use std::collections::BTreeMap;\n' + ''.join(f'    pub fn f{i}(x: u32) -> String {{ let mut m = BTreeMap::new(); m.insert(x, format!("{{x}}-{{:?}}", vec![{i}u8])); if x > {7 + (v if i == 0 else 0)} {{ m.insert(3, [1, 2, 3][x as usize % 4].to_string()); }} format!("{{m:?}}") }}\n' for i in range(g)) + '}\n'
def membres(b):
    h, i = hashlib.sha256(), 8
    while i < len(b):
        m, t = b[i:i + 16], int(b[i + 48:i + 58]); c = b[i + 60:i + 60 + t]; i += 60 + t + t % 2
        if not m.startswith((b'lib.rmeta', b'/ ', b'/SYM64')): h.update(m + c)
    return h.hexdigest()
def histoire(h):
    H = random.Random(graine * 1000 + h); d = f'{W}/{h}'; os.makedirs(d); M = [[k, H.choice([1, 3, 12, 30]), 0] for k in range(H.choice([1, 1, 2, 3]))]; suivant = 10; r = collections.Counter(); avant = None; debug = H.choice(['0', '1', '2'])
    lib = H.random() < .6; options = ['--crate-type', 'lib' if lib else 'bin']
    def build(cache, graphe):
        shutil.rmtree(d + '/o', ignore_errors=True); os.makedirs(d + '/o'); J = d + '/journal'; os.path.exists(J) and os.remove(J)
        e = {k: v for k, v in os.environ.items() if not k.startswith(('RUST', 'CARGO'))} | {'RUSTC_MODULE_CACHE': d + '/' + cache, 'RUSTC_MODULE_CACHE_LOG': J, 'XDG_CACHE_HOME': d + '/xdg', 'RUSTC_GRAPH_FREE': '100'} | ({'RUSTC_RELEASE_GRAPH': '1'} if graphe else {})
        p = subprocess.run([B + '/bin/rustc', '--crate-name', 'x', '--edition=2024', 'x.rs', *options, '--emit=dep-info,metadata,link', '-Copt-level=3', '-Cembed-bitcode=no', '-Cdebuginfo=' + debug, '--out-dir', d + '/o'], cwd=d, env=e, capture_output=True, text=True)
        if p.returncode: print('ÉCHEC', h, p.stderr[-1500:], flush=True); return None, {}
        b = open(d + ('/o/libx.rlib' if lib else '/o/x'), 'rb').read(); l = collections.Counter(tuple(x.split('\t')[:2]) for x in open(J)) if os.path.exists(J) else {}
        return membres(b) if lib else hashlib.sha256(b).hexdigest(), l
    for pas in range(H.choice([4, 6, 8])):
        if pas:
            q = H.choice(['plus', 'plus', 'moins', 'moins', 'corps', 'taille', 'ligne', 'rien'])
            if q == 'plus': M.append([suivant, H.choice([1, 12, 30]), 0]); suivant += 1
            elif q == 'moins' and len(M) > 1: M.pop(H.randrange(len(M)))
            elif q == 'corps': H.choice(M)[2] += 1
            elif q == 'taille': H.choice(M)[1] = H.choice([1, 3, 12, 30])
        open(d + '/x.rs', 'w').write('\n' * H.randrange(3) + ''.join(module(*m) for m in M) + ('' if lib else 'fn main() { let a = std::env::args().count() as u32; ' + ' '.join(f'println!("{{}}", m{k}::f{i}(a));' for k, g, _ in M for i in range(g)) + ' }\n'))
        a, l = build('cache', True); seul = not any(k[0] == 'optimized' or k == ('graph', 'found') for k in l); r['une unité' if seul else 'plusieurs'] += 1; r['passages'] += avant is not None and avant != seul; avant = seul; r['reprises'] += l.get(('graph', 'found'), 0); r['objets repris'] += l.get(('object', 'found'), 0)
        for nom, g in (('graphe', True), ('sans graphe', False)):
            shutil.rmtree(d + '/froid', ignore_errors=True); b, _ = build('froid', g); r['comparés'] += 1
            if a != b or a is None: r['ÉCARTS'] += 1; print('ÉCART', h, pas, nom, M, 'lib' if lib else 'bin', flush=True); shutil.copytree(d, f'{W}/garde-{h}-{pas}', dirs_exist_ok=True)
    r['ÉCARTS'] or shutil.rmtree(d); return r
with ThreadPoolExecutor(int(os.environ.get('J', '4'))) as x: R = sum(x.map(histoire, range(n)), collections.Counter())
print(os.path.basename(tc), 'graine', graine, dict(R), ';', R['ÉCARTS'], 'écarts'); R['ÉCARTS'] or shutil.rmtree(W); sys.exit(bool(R['ÉCARTS'] or not R['reprises'] or not R['passages']))
