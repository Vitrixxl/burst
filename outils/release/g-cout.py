#!/usr/bin/env python3
"""g-cout.py <chaîne> <projet> <tours> [fichier] : build --release avec et sans le graphe, versions alternées : à froid (crates de l'espace de travail seules), puis à chaque tour rien de vrai (une ligne vide), une ligne de plus dans une fonction,
une constante changée. Instructions, secondes, CPU de tout le build ; RAM et secondes de la plus grosse crate ; place du cache. FROID=n : builds à froid.
PHASE=prepare : compile les dépendances et garde tout, même sur une machine occupée ; PHASE=mesure : mesure sur ce qui est préparé. FIN=<secondes depuis 1970> : pas de nouveau tour qui la dépasserait."""
import glob, os, re, shutil, statistics as st, subprocess, sys, time
P = os.environ["PARTAGE"]; tc, projet, tours, *f = sys.argv[1:]; B = f"{P}/tc/{tc}/bin"
F = f[0] if f else {"hub": "crates/coeur/src/commandes.rs", "hub-git": "crates/coeur/src/commandes.rs", "fleet": "src/routes/projects.rs", "ripgrep": "crates/core/main.rs", "just": "src/run.rs"}[projet]
CONF = {"just": ["--config", "profile.release.lto=false", "--config", "profile.release.codegen-units=16"]}.get(projet, []); S = f"{P}/target/cout-{projet}-{tc}"; J = S + "/note"; PHASE = os.environ.get("PHASE"); FIN = float(os.environ.get("FIN", "inf"))
if PHASE != "mesure":
    shutil.rmtree(S, ignore_errors=True); os.makedirs(S)
    if projet == "fleet": os.symlink(f"{P}/bench/api", S + "/api")
    for m in "sg": shutil.copytree(f"{P}/bench/{projet}", f"{S}/{m}", symlinks=True)
orig = open(f"{P}/bench/{projet}/{F}").read(); m = re.search(r"\n(?:pub(?:\([a-z]+\))? )?(?:async )?fn [^\n;]*\{\n", orig); k = 10**8; lignes, vides = [], 0
def ecrit():
    for d in "sg": open(f"{S}/{d}/{F}", "w").write(orig[:m.end()] + "".join(f"    std::hint::black_box({x}u64);\n" for x in lignes) + orig[m.end():] + "\n" * vides)
base = {k: v for k, v in os.environ.items() if not k.startswith(("CARGO", "RUST"))}
def go(d, garde=True):
    env = {**base, "RUSTC": B + "/rustc", "RUSTC_WRAPPER": P + "/outils/note", "NOTE": J, "CARGO_TARGET_DIR": f"{S}/{d}-t", "RUSTFLAGS": "-Clinker-features=-lld --cap-lints=warn", "CARGO_MAGASIN": "0", "CARGO_SEMIS": "0", "CARGO_TERM_COLOR": "never", "CARGO_BUILD_JOBS": os.environ.get("JOBS", "6")}
    env["CARGO_RELEASE_GRAPH"] = "0"; env["RUSTC_GRAPH_FREE"] = "3000"
    if glob.glob(f"{P}/tc/{tc}/lib/libgit2*"): env["LD_LIBRARY_PATH"] = f"{P}/tc/{tc}/lib"  # un Cargo construit sur une autre machine
    if d == "g": env.update(RUSTC_RELEASE_GRAPH="1", CARGO_RELEASE_GRAPH="1")
    open(J, "w").close(); r = subprocess.run([P + "/outils/compte", "nice", "-n", "19", B + "/cargo", "build", "--release", *CONF], cwd=f"{S}/{d}", env=env, capture_output=True, text=True)
    if r.returncode: sys.exit(r.stderr[-3000:])
    x = re.search(r"COMPTE ([\d.]+) Gi\s+mur ([\d.]+) s\s+cpu ([\d.]+)", r.stderr); n = max((l.split("\t") for l in open(J)), key=lambda l: int(l[4]))
    return float(x[1]), float(x[2]), float(x[3]), int(n[7]), float(n[5])
def paquets(d): return {m[1] for f in glob.glob(f"{S}/{d}/**/Cargo.toml", recursive=True) if (m := re.search(r'^\[package\][^\[]*?^name\s*=\s*"([^"]+)"', open(f).read(), re.S | re.M))}
r = {}
if PHASE != "mesure":
    ecrit()
    for d in "sg": go(d)
if PHASE == "prepare": print(projet, "prêt"); sys.exit()
def note(quoi, d): r.setdefault(quoi, {"s": [], "g": []})[d].append(go(d))
for t in range(int(os.environ.get("FROID", "2"))):
    for d in "sg" if t % 2 else "gs":
        for n in paquets(d): shutil.rmtree(f"{S}/{d}-t/release/build/{n}", ignore_errors=True)
        note("à froid", d)
debut = time.time()
for t in range(int(tours)):
    if t and time.time() + (time.time() - debut) / t > FIN: print(f"  arrêt après {t} tours : l'heure"); break
    for quoi in ("ligne vide", "une ligne", "constante"):
        k += 1
        if quoi == "ligne vide": vides += 1
        elif quoi == "une ligne": lignes.append(k)
        else: lignes[-1] = k
        ecrit()
        for d in "sg" if t % 2 else "gs": note(quoi, d)
print(f"{projet}, médianes ; sans → avec le graphe"); med = lambda l, i: st.median(x[i] for x in l)
for quoi, x in r.items(): print(f"  {quoi:10} ({len(x['s'])}) " + " ; ".join(f"{nom} {med(x['s'], i):.{p}f} → {med(x['g'], i):.{p}f}" for i, nom, p in ((0, "G", 1), (1, "s", 2), (2, "CPU", 1), (3, "RAM de la grosse crate, Mo", 0), (4, "s de la grosse crate", 2))))
def place(d): return subprocess.run(f"find {S}/{d}-t -name 'modules-*' -type d -print0 | du -sc --files0-from=- | tail -1 | cut -f1; du -s {S}/{d}-t | cut -f1", shell=True, capture_output=True, text=True).stdout.split()
a, b = place("s"), place("g"); print(f"  place du cache, Mo : {int(a[0]) // 1024} → {int(b[0]) // 1024} ; tout target : {int(a[1]) // 1024} → {int(b[1]) // 1024}"); os.environ.get("GARDE") or shutil.rmtree(S)
