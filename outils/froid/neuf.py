"""neuf.py <chaîne> <projet> <check|build|test> <nom> : un build à froid, chaque rustc profilé (PROFIL=0 : sans), cœurs occupés toutes les 50 ms, durée des scripts et vrai graphe de Cargo. Écrit res/<nom>.json. FILS=n : limite les cœurs. ENVS="X=Y …"."""
import glob, json, os, re, shutil, subprocess, sys, threading, time
R = os.path.expanduser("~/.cache/rustc-rapide"); W = R + "/neuf"; tc, projet, sorte, nom = sys.argv[1:5]; P = json.load(open(R + "/projets.json"))[projet]; B = f"{R}/tc/{tc}/bin"; T = f"{R}/target/neuf-{nom}"; S = f"{W}/tmp-{nom}"
for d in (T, S): shutil.rmtree(d, True)
os.makedirs(S + "/prof"); N = S + "/note"; open(N, "w").close(); D = f"{R}/bench/{P['dir']}"; profil = os.environ.get("PROFIL", "1") != "0"; cmd = {"check": ["check"], "build": ["build"], "test": ["test", "--no-run"]}[sorte] + P.get("args", []); fils = int(os.environ.get("FILS", os.cpu_count()))
env = {k: v for k, v in os.environ.items() if not k.startswith(("CARGO", "RUST"))}
env.update(RUSTC=B + "/rustc", RUSTC_WRAPPER=W + "/note", CARGO_TARGET_X86_64_UNKNOWN_LINUX_GNU_LINKER=W + "/edl", CC_VRAI=os.path.expanduser("~/.cargo/cc-rapide"), NOTE=N, CARGO_TARGET_DIR=T, RUSTFLAGS="-Clinker-features=-lld --cap-lints=warn", CARGO_MAGASIN="0", CARGO_SEMIS="0", CARGO_TERM_COLOR="never", CARGO_NET_OFFLINE="true", CARGO_BUILD_JOBS=str(fils), **dict(x.split("=", 1) for x in os.environ.get("ENVS", "").split()))
if profil: env.update(PROF=S + "/prof", PROF_TOUT="1")
g = subprocess.run([B + "/cargo", *cmd, "--unit-graph", "-Zunstable-options"], cwd=D, env={**env, "RUSTC_BOOTSTRAP": "1", "RUSTC_WRAPPER": ""}, capture_output=True, text=True); graphe = json.loads(g.stdout) if g.returncode == 0 else sys.exit(g.stderr[-900:])
def cpu(): x = list(map(int, open("/proc/stat").readline().split()[1:9])); return (sum(x) - x[3] - x[4]) / 100, x[2] / 100
C = []; stop = threading.Event()
def regarde():
    while not stop.wait(.05): C.append((time.time(), *cpu()))
for _ in range(40):  # au calme
    a = cpu()[0]; time.sleep(.5)
    if cpu()[0] - a < .05 * .5 * os.cpu_count(): break
repos = cpu()[0]; t = threading.Thread(target=regarde); t.start(); a = time.time()
r = subprocess.run((["taskset", "-c", f"0-{fils - 1}"] if fils < os.cpu_count() else []) + [B + "/cargo", *cmd, "--timings"], cwd=D, env=env, capture_output=True, text=True); b = time.time(); stop.set(); t.join()
if r.returncode: sys.exit(r.stderr[-2500:])
h = open(sorted(glob.glob(T + "/cargo-timings/cargo-timing-2*.html"))[-1]).read(); U = json.loads(re.search(r"const UNIT_DATA = (\[.*?\]);\n", h, re.S).group(1))
L = [l.rstrip("\n").split("\t") for l in open(N)]; E = ""
if profil:
    f = [q for q in glob.glob(S + "/prof/*.mm_profdata") if os.path.getsize(q) > 1000]; E = subprocess.run([W + "/evenements", os.environ.get("MIN_US", "100"), *f], capture_output=True, text=True, check=True).stdout; open(f"{W}/res/{nom}.tsv", "w").write(E)
x = dict(nom=nom, tc=tc, projet=projet, sorte=sorte, fils=fils, debut=a, fin=b, coeurs=C, graphe=graphe, timings=U, rustc=[dict(nom=l[0], sorte=l[1], type=l[2], g=float(l[4]) / 1e3, mur=float(l[5]), cpu=float(l[6]), ram=int(l[7]), debut=float(l[8]), src=l[9], pid=int(l[10]), ef=l[11]) for l in L]); json.dump(x, open(f"{W}/res/{nom}.json", "w"))
print(f"{nom} : {b - a:.2f} s, CPU {C[-1][1] - C[0][1]:.0f} s (système {C[-1][2] - C[0][2]:.0f}), {sum(r['g'] for r in x['rustc']):.0f} G, {len(L)} processus, {len(U)} unités, {len(graphe['units'])} dans le graphe, {len(E.splitlines())} événements"); shutil.rmtree(T, True); shutil.rmtree(S, True)
