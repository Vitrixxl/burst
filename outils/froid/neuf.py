"""neuf.py <chaîne> <projet> <check|build|test> <nom> : un build à froid, chaque rustc profilé (PROFIL=0 : sans), cœurs occupés toutes les 50 ms, durée des scripts et vrai graphe de Cargo. Écrit res/<nom>.json. FILS=n : limite les cœurs. ENVS="X=Y …"."""
import glob, json, os, re, shutil, subprocess, sys, threading, time
R = os.path.expanduser("~/.cache/rustc-rapide"); W = R + "/neuf"; tc, projet, sorte, nom = sys.argv[1:5]; P = json.load(open(R + "/projets.json"))[projet]; B = f"{R}/tc/{tc}/bin"; T = f"{R}/target/neuf-{nom}"; S = f"{W}/tmp-{nom}"
for d in (T, S): shutil.rmtree(d, True)
os.makedirs(S + "/prof"); N = S + "/note"; open(N, "w").close(); D = f"{R}/bench/{P['dir']}"; profil = os.environ.get("PROFIL", "1") != "0"; cmd = {"check": ["check"], "build": ["build"], "test": ["test", "--no-run"]}[sorte] + P.get("args", []); fils = int(os.environ.get("FILS", os.cpu_count()))
env = {k: v for k, v in os.environ.items() if not k.startswith(("CARGO", "RUST"))}
env.update(RUSTC=B + "/rustc", RUSTC_WRAPPER=W + "/note", CARGO_TARGET_X86_64_UNKNOWN_LINUX_GNU_LINKER=W + "/edl", CC_VRAI=os.path.expanduser("~/.cargo/cc-rapide"), NOTE=N, CARGO_TARGET_DIR=T, RUSTFLAGS="-Clinker-features=-lld --cap-lints=warn", CARGO_MAGASIN="0", CARGO_SEMIS="0", CARGO_TERM_COLOR="never", CARGO_NET_OFFLINE="true", CARGO_BUILD_JOBS=str(fils))
env.update(x.split("=", 1) for x in os.environ.get("ENVS", "").split())
if profil: env.update(PROF=S + "/prof", PROF_TOUT="1")
g = subprocess.run([B + "/cargo", *cmd, "--unit-graph", "-Zunstable-options"], cwd=D, env={**env, "RUSTC_BOOTSTRAP": "1", "RUSTC_WRAPPER": ""}, capture_output=True, text=True); graphe = json.loads(g.stdout) if g.returncode == 0 else sys.exit(g.stderr[-900:])
def cpu(): x = list(map(int, open("/proc/stat").readline().split()[1:9])); return (sum(x) - x[3] - x[4]) / 100, x[2] / 100
C = []; stop = threading.Event()
RAM = []; P0 = [0]
def photo(sid):
    """RAM propre de tout ce que Cargo a lancé, et de qui"""
    t = 0; m = (0, "")
    for q in os.listdir("/proc"):
        if not q.isdigit(): continue
        try:
            if int(open(f"/proc/{q}/stat").read().rsplit(")", 1)[1].split()[3]) != sid: continue
            a = int(re.search(r"RssAnon:\s+(\d+)", open(f"/proc/{q}/status").read())[1]) // 1024; t += a
            if a > m[0]: m = (a, q)
        except (OSError, TypeError, IndexError): pass
    return t, m[0]
def regarde():
    while not stop.wait(.05):
        C.append((time.time(), *cpu()))
        if os.environ.get("RAM") and P0[0]: RAM.append((time.time(), *photo(P0[0])))
bon = 0  # au calme : 3 s de suite ; CALME : combien de secondes attendre au plus
for _ in range(2 * int(os.environ.get("CALME", "20"))):
    a = cpu()[0]; time.sleep(.5); bon = bon + 1 if cpu()[0] - a < .06 * .5 * os.cpu_count() else 0
    if bon == 6: break
if bon < 6 and int(os.environ.get("CALME", "20")) > 20: print("jamais au calme"); sys.exit(4)
repos = cpu()[0]; t = threading.Thread(target=regarde); t.start(); a = time.time()
SORTIE = open(S + "/sortie", "w+"); q = subprocess.Popen((["taskset", "-c", f"0-{fils - 1}"] if fils < os.cpu_count() else []) + [B + "/cargo", *cmd, "--timings"], cwd=D, env=env, stdout=SORTIE, stderr=SORTIE, start_new_session=True); P0[0] = q.pid; code = q.wait(); b = time.time(); stop.set(); t.join()
if code: SORTIE.seek(0); sys.exit(SORTIE.read()[-2500:])
h = open(sorted(glob.glob(T + "/cargo-timings/cargo-timing-2*.html"))[-1]).read(); U = json.loads(re.search(r"const UNIT_DATA = (\[.*?\]);\n", h, re.S).group(1))
L = [l.rstrip("\n").split("\t") for l in open(N)]; E = ""
if profil:
    f = [q for q in glob.glob(S + "/prof/*.mm_profdata") if os.path.getsize(q) > 1000]; E = subprocess.run([W + "/evenements", os.environ.get("MIN_US", "100"), *f], capture_output=True, text=True, check=True).stdout; open(f"{W}/res/{nom}.tsv", "w").write(E)
x = dict(nom=nom, tc=tc, projet=projet, sorte=sorte, fils=fils, debut=a, fin=b, pointe=max((m for _, m, _ in RAM), default=0), coeurs=C, graphe=graphe, timings=U, rustc=[dict(nom=l[0], sorte=l[1], type=l[2], g=float(l[4]) / 1e3, mur=float(l[5]), cpu=float(l[6]), ram=int(l[7]), debut=float(l[8]), src=l[9], pid=int(l[10]), ef=l[11]) for l in L]); json.dump(x, open(f"{W}/res/{nom}.json", "w"))
x_autres = (C[-1][1] - C[0][1] - sum(r["cpu"] for r in x["rustc"])) / (b - a) / os.cpu_count(); pollue = x_autres > float(os.environ.get("AUTRES", "9"))
print(f"{nom} : {b - a:.2f} s, " + (f"pointe {x['pointe']} Mo, " if RAM else "") + f"CPU {C[-1][1] - C[0][1]:.0f} s (système {C[-1][2] - C[0][2]:.0f}), {sum(r['g'] for r in x['rustc']):.0f} G, {len(L)} processus, {len(U)} unités, {len(graphe['units'])} dans le graphe, {len(E.splitlines())} événements, autres {100 * x_autres:.0f} % de la machine{" : POLLUÉ" if pollue else ""}"); shutil.rmtree(T, True); shutil.rmtree(S, True)
sys.exit(3 if pollue else 0)
