"""g-verrous.py <chaîne instrumentée> <part i/n> [aides] : tests/ui en --release à travers le graphe, trois fois (à froid, une ligne de plus en tête, une fonction de plus à la fin), avec des aides.
Dit quelles requêtes et quelles attentes partent avec un verrou en main (relecture-programmes/verrous.patch). D'après t10.py de la relecture."""
import collections, concurrent.futures as cf, glob, os, re, resource, shutil, subprocess, sys, time
resource.setrlimit(resource.RLIMIT_AS, (5 << 29, 5 << 29))
R = os.path.expanduser('~/.cache/rustc-rapide'); tc, part = sys.argv[1:3]; aides = sys.argv[3] if len(sys.argv) > 3 else '6'; i, n = map(int, part.split('/')); SRC = R + '/src/graphe-src/tests/ui'; W = f'/dev/shm/g-verrous-{i}-{n}'; shutil.rmtree(W, ignore_errors=True); os.makedirs(W)
SANS_FIN = {x + '.rs' for x in 'field-access-after-const-eval-fail-in-ty infinite_loop issue-52475 issue-70723 do-not-ice-on-field-access-of-err-type long-constant-evaluation-cause-dead-code long-constant-evaluation-cause-ice-in-sty infinite-recursion-in-ctfe no-ice-on-inference-failure fixpoint-exponential-growth cycle-modulo-ambig-aliases recursive-hidden-type-canonicalization exponential-trait-goals lack-of-wfcheck-gat-generic-const-args'.split()}
F = sorted(os.path.join(d, f) for d, _, fs in os.walk(SRC) for f in fs if f.endswith('.rs') and '/auxiliary' not in d and f not in SANS_FIN)[i::n]
def un(x):
    k, f = x; s = open(f, errors='replace').read(); ed = re.search(r'//@\s*(?:\[\w+\]\s*)?edition:\s*(\d+)', s); d = f'{W}/{k}'; os.makedirs(d + '/o'); r = []; fl = re.findall(r'//@ compile-flags:(.*)', s); plus = [y for l in fl for y in l.split() if y.startswith(('-Z', '--cfg=')) and not re.search('threads|parse|unpretty|print|dump|time|incremental', y)]
    e = {k: v for k, v in os.environ.items() if not k.startswith(('CARGO', 'RUST'))} | {'RUSTC_BOOTSTRAP': '1', 'RUSTC_JOBS_FRONTEND': aides, 'RUSTC_HELD_LOG': f'{W}/verrous-{k % 64}', 'RUSTC_ICE': '0', 'RUST_BACKTRACE': '0', 'RUSTC_MODULE_CACHE': d + '/cache', 'RUSTC_RELEASE_GRAPH': '1', 'RUSTC_MODULE_CACHE_LOG': f'{W}/journal-{k % 64}', 'XDG_CACHE_HOME': W}
    args = [R + '/graphe/tc/' + tc + '/bin/rustc', '--crate-name', 'x', f'--edition={ed[1] if ed else 2015}', d + '/x.rs', '--error-format=json', '--json=diagnostic-rendered-ansi,artifacts', '--emit=dep-info,metadata,link', '--crate-type', 'lib', '--out-dir', d + '/o', '--cap-lints=warn', '-Copt-level=2', '-Ccodegen-units=4', '-Cembed-bitcode=no', *plus]
    for t in (s, '\n' + s, '\n' + s + '\npub fn neuve_de_plus(x: u32) -> u32 { x.wrapping_mul(3) ^ 5 }\n'):
        open(d + '/x.rs', 'w').write(t)
        try: q = subprocess.run(args, env=e, cwd=os.path.dirname(f), capture_output=True, text=True, errors='replace', timeout=40); r.append('plante : ' + ' / '.join(x[:160] for x in re.findall(r'panicked at [^\n]*\n?[^\n]*', q.stderr)[:1]).replace('\n', ' ') if 'panicked at' in q.stderr else 'ok' if q.returncode == 0 else 'erreur')
        except subprocess.TimeoutExpired: r.append('LONG'); break
    shutil.rmtree(d, ignore_errors=True); return f, r
C = collections.Counter(); t0 = time.time()
with cf.ThreadPoolExecutor(int(os.environ.get('J', '3'))) as x:
    for f, r in x.map(un, enumerate(F)):
        for q in r: C[q.split(' ')[0]] += 1
        if 'LONG' in r or any(q.startswith('plante') for q in r): print(os.path.relpath(f, SRC), *r, flush=True)
V = collections.defaultdict(lambda: [0, set(), '']); G = collections.Counter()
for g in glob.glob(W + '/verrous-*'):
    for l in open(g, errors='replace'):
        p = l.rstrip('\n').split('\t')
        if len(p) < 4: continue
        v = V[(p[0], p[2])]; v[0] += 1; v[1].add(p[1]); v[2] = v[2] or p[3]
for g in glob.glob(W + '/journal-*'):
    for l in open(g, errors='replace'): G[l.split('\t')[0] + ' ' + l.split('\t')[1]] += l.startswith(('graph', 'optimized'))
for (quoi, ou), (c, q, pile) in sorted(V.items(), key=lambda x: -x[1][0]): print(f'{c:6} {quoi:8} {ou} : {", ".join(sorted(q)[:8])}{" …" if len(q) > 8 else ""}\n         {pile[:700]}')
print(f'{tc} {part} aides={aides} : {len(F)} fichiers, {dict(C)}, {len(V)} endroits, traversé {dict(x for x in G.items() if x[1])}, {time.time() - t0:.0f} s'); shutil.rmtree(W)
