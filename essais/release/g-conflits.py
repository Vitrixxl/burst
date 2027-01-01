#!/usr/bin/env python3
"""g-conflits.py <chaîne> [tours] [à la fois] [graine] : plusieurs rustc en même temps sur le même dossier de cache et de graphe, avec des sources et des options différentes, dont certains sont tués. Chacun de ceux qui finissent doit réussir
sans rien afficher, et donner le programme d'un rustc seul sans cache rempli."""
import collections, concurrent.futures as cf, hashlib, os, random, re, shutil, signal, subprocess, sys, time
P = os.environ["PARTAGE"]; tc = sys.argv[1]; tours = int((sys.argv + ["50"])[2] if len(sys.argv) > 2 else 50); N = int(sys.argv[3]) if len(sys.argv) > 3 else 8; A = random.Random(int(sys.argv[4]) if len(sys.argv) > 4 else 1)
R = f"{P}/tc/{tc}/bin/rustc"; S = f"{P}/target/conflits-{tc}-{sys.argv[4] if len(sys.argv) > 4 else 1}"; shutil.rmtree(S, ignore_errors=True); os.makedirs(S + "/src")
def source(k, f):
    f = f"{S}/src/{f}"; os.makedirs(f, exist_ok=True)
    open(f + "/main.rs", "w").write("\n" * (k % 4) + "".join(f"mod m{i} {{\n" + "".join(f"    #[inline(never)] pub fn f{j}(x: u64) -> u64 {{ let v: Vec<u64> = (0..x).map(|y| y * {i} + {j}{f' + {k}' if (i, j) == (k % 20, 1) else ''}).collect(); v[(x / 2) as usize] + v.iter().sum::<u64>() }}\n" for j in range(4)) + "}\n" for i in range(20)) + "struct Tab<T, const N: usize>([T; N]);\ntype T16 = Tab<u8, 16>;\nstruct Deux(T16, Tab<T16, { 1 + 1 }>);\nimpl Deux { fn taille() -> usize { std::mem::size_of::<Deux>() } }\nfn main() { println!(\"{} {}\", Deux::taille(), " + " + ".join(f"m{i}::f{i % 4}(5)" for i in range(20)) + "); }\n"); return f
OPT = [("-Cdebuginfo=1", "-Ccodegen-units=16"), ("-Cdebuginfo=0", "-Ccodegen-units=16"), ("-Cdebuginfo=2", "-Ccodegen-units=5"), ("-Cdebuginfo=1", "-Ccodegen-units=16", "-Cdebug-assertions=on")]
def go(f, o, sortie, cache, tue=None):
    os.makedirs(sortie, exist_ok=True); env = {a: b for a, b in os.environ.items() if not a.startswith(("CARGO", "RUST"))}; env.update(RUSTC_MODULE_CACHE=cache, XDG_CACHE_HOME=S + "/xdg", RUSTC_MODULE_CACHE_LOG=sortie + "/j"); 
    if cache == S + "/cache": env["RUSTC_RELEASE_GRAPH"] = "1"
    p = subprocess.Popen(["nice", "-n", "19", R, "--crate-name", "conflit", "--edition=2021", "main.rs", "--emit=dep-info,metadata,link", "-Copt-level=3", "-Cembed-bitcode=no", *OPT[o], "-Cmetadata=abcdef", "-Clinker-features=-lld", "--out-dir", sortie], cwd=f"{S}/src/{f}", env=env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, process_group=0)
    try: e = p.communicate(timeout=tue)[1]
    except subprocess.TimeoutExpired: os.killpg(p.pid, signal.SIGKILL); p.communicate(); return None
    j = [x.split("\t")[:2] for x in open(sortie + "/j")] if os.path.exists(sortie + "/j") else []; return p.returncode, e, hashlib.md5(open(sortie + "/conflit", "rb").read()).hexdigest() if p.returncode == 0 else None, j.count(["graph", "found"]), j.count(["optimized", "found"])
seul = {}
def reference(k, f, o):
    if (k, f, o) not in seul: seul[k, f, o] = go(f, o, S + "/seul", S + "/vide")[1:3]; shutil.rmtree(S + "/vide", ignore_errors=True); shutil.rmtree(S + "/seul")
    return seul[k, f, o]
mal = tues = finis = graphe = cache = 0; quoi = collections.Counter(); durees = [.5]
for t in range(tours):
    # Le plus souvent tous compilent la même source, qui vient de changer ; sinon chacun la sienne, dans un autre dossier
    ks = [A.randrange(12)] if A.random() < .75 else [A.randrange(12) for _ in range(3)]; f = (lambda k: "v") if len(ks) == 1 else (lambda k: f"v{k}"); [source(k, f(k)) for k in ks]; o = [0, 0, 0, 1, 2, 3] if A.random() < .5 else [0]; L = [(A.choice(ks), A.choice(o), A.random() < .15) for _ in range(N)]; d = time.time()
    with cf.ThreadPoolExecutor(N) as ex: r = list(ex.map(lambda x: go(f(x[1][0]), x[1][1], f"{S}/o{x[0]}", S + "/cache", A.uniform(.05, durees[-1]) if x[1][2] else None), enumerate(L)))
    durees.append(time.time() - d); [shutil.rmtree(f"{S}/o{i}", ignore_errors=True) for i in range(N)]
    for (k, o, _), x in zip(L, r):
        if x is None: tues += 1; continue
        finis += 1; graphe += x[3]; cache += x[4]; pb = "échec" if x[0] else "message" if x[1] != reference(k, f(k), o)[0] else "programme" if x[2] != reference(k, f(k), o)[1] else ""
        if pb and x[0]: open(f"{S}/echec-{mal}", "w").write(x[1])
        if pb: mal += 1; quoi[pb + " : " + re.sub(r"`[^`]*`|\d+", "…", (x[1].strip().splitlines() or [""])[0])[:150]] += 1
print(f"{tours} tours de {N} rustc : {finis} finis, {tues} tués, {graphe} unités par le graphe, {cache} par le cache, {mal} écarts"); [print("  ", n, q) for q, n in quoi.most_common(8)]; mal or shutil.rmtree(S); sys.exit(bool(mal))
