"""mesure.py <chaîne> <projet> <nom> <étapes…> : cargo build --release sans LTO après chaque étape, dossier neuf d'abord. Étape : un commit, ou C (une constante changée), E (une ligne de plus), R (une ligne vide en haut).
J=6 : tâches. PROFIL=1 : garde le -Zself-profile des crates locales. SANS=1 : sans cache des unités. ENVS="X=Y …". Écrit res/<nom>.jsonl : une ligne par build."""
import glob, json, os, re, shutil, subprocess, sys, time
W = os.path.expanduser("~/.cache/rustc-rapide/secondes"); tc, projet, nom, *etapes = sys.argv[1:]; B = f"{W}/tc/{tc}/bin"; S = f"/dev/shm/secondes/{nom}"; T = S + "/t"; N = S + "/note"; os.makedirs(W + "/res", exist_ok=True)
C = json.load(open(W + "/projets.json"))[projet]; SOUS, MOD, CMD = C.get("sous", "."), C["fichier"], C.get("commande", ["--release"])  # propre à la machine : où est la crate, le fichier à modifier, comment la compiler
shutil.rmtree(S, True); os.makedirs(S); subprocess.run(["git", "clone", "-q", f"{W}/bench/{projet}", S + "/src"], check=True); D = os.path.normpath(f"{S}/src/{SOUS}")
if C.get("voisins"):  # le projet lit des fichiers à côté de lui
    os.makedirs(S + "/x"); shutil.move(S + "/src", S + "/x/src-crate"); D = S + "/x/src-crate"
    for q in C["voisins"]: os.path.exists(f"{W}/../bench/{q}") and os.symlink(os.path.realpath(f"{W}/../bench/{q}"), f"{S}/x/{q}")
env = {k: v for k, v in os.environ.items() if not k.startswith(("CARGO", "RUST"))}
env.update(CARGO_HOME=W + "/cargo-home", RUSTC=B + "/rustc", RUSTC_WRAPPER=W + "/note", CARGO_TARGET_X86_64_UNKNOWN_LINUX_GNU_LINKER=W + "/edl", CC_VRAI=os.path.expanduser("~/.cargo/cc-rapide"), NOTE=N, CARGO_TARGET_DIR=T, RUSTFLAGS="-Clinker-features=-lld --cap-lints=warn",
    CARGO_MAGASIN="0", CARGO_SEMIS="0", CARGO_TERM_COLOR="never", CARGO_NET_OFFLINE="true", CARGO_BUILD_JOBS=os.environ.get("J", "6"), CARGO_PROFILE_RELEASE_LTO="off" if projet != "hub-git" else "false", **dict(x.split("=", 1) for x in os.environ.get("ENVS", "").split()))
if projet == "just": env.update(CARGO_PROFILE_RELEASE_LTO="false", CARGO_PROFILE_RELEASE_CODEGEN_UNITS="16")
env["CARGO_PROFILE_RELEASE_LTO"] = "false"
if os.environ.get("SANS"): env["CARGO_MODULE_CACHE"] = "0"
def cpu(): x = list(map(int, open("/proc/stat").readline().split()[1:9])); return (sum(x) - x[3] - x[4]) / os.sysconf("SC_CLK_TCK")
def calme():
    for _ in range(60):
        a = cpu(); time.sleep(1)
        if (cpu() - a) / os.cpu_count() < 0.05: return
k = int(time.time()) % 10**8; lignes = [k]; vide = 0
def edite():
    f = f"{D}/{MOD}"; s = re.sub(r"\n    [^\n]*// banc", "", open(f).read()).lstrip("\n"); m = re.search(r"\n(?:pub(?:\([a-z]+\))? )?(?:async )?fn [^\n;]*\{\n", s); p = m.end() - 1
    open(f, "w").write("\n" * vide + s[:p] + "".join(f"\n    std::hint::black_box({y}u64); // banc" for y in lignes) + s[p:])
import atexit; atexit.register(shutil.rmtree, S, True)
R = open(f"{W}/res/{nom}.jsonl", "w"); edits = all(e in "CER" for e in etapes)
if not edits: subprocess.run(["git", "checkout", "-q", "--detach", "-f", etapes[0]], cwd=D, check=True); etapes = ["-"] + etapes[1:]
else: etapes = ["-"] + etapes; edite()
for e in etapes:
    k += 1
    if e == "C": lignes[0] = k; edite()
    elif e == "E": lignes.append(k); edite()
    elif e == "R": vide += 1; edite()
    elif e != "-": subprocess.run(["git", "checkout", "-q", "--detach", "-f", e], cwd=D, check=True)
    P = S + "/prof"; shutil.rmtree(P, True); os.makedirs(P); open(N, "w").close(); CL, IL = S + "/cachelog", S + "/importlog"; [open(q, "w").close() for q in (CL, IL)]; env.update(RUSTC_MODULE_CACHE_LOG=CL); calme(); c0 = cpu(); a = time.time()
    r = subprocess.run([W + "/compte", "nice", "-n", "19", B + "/cargo", "build", *CMD, *[y for c in os.environ.get("CONF", "").split(";") if c for y in ("--config", c)]], cwd=D, env={**env, **({"PROF": P} if os.environ.get("PROFIL") else {})}, capture_output=True, text=True, errors="replace"); b = time.time(); c1 = cpu()
    if r.returncode: print(e, "ÉCHEC", r.stderr[-1800:]); (sys.exit(1) if e == "-" else None); continue
    m = re.search(r"COMPTE ([\d.]+) Gi\s+mur ([\d.]+) s\s+cpu ([\d.]+)", r.stderr); L = [l.rstrip("\n").split("\t") for l in open(N)]
    x = dict(etape=e, mur=float(m[2]), cpu=float(m[3]), g=float(m[1]), debut=a, fin=b, autres=round((c1 - c0 - float(m[3])) / (b - a) / os.cpu_count(), 3), rustc=[dict(nom=l[0], sorte=l[1], type=l[2], g=float(l[4]) / 1e3, mur=float(l[5]), cpu=float(l[6]), ram=int(l[7]), debut=float(l[8]), src=l[9], pid=int(l[10])) for l in L])
    if os.environ.get("PROFIL"):
        f = [q for q in glob.glob(P + "/*.mm_profdata") if os.path.getsize(q) > 1000 or print("      profil vide :", os.path.basename(q))]; o = f"{W}/res/{nom}-{e}.tsv"
        if f: open(o, "w").write(subprocess.run([W + "/evenements", "100", *f], capture_output=True, text=True, check=True).stdout)
    c = {}
    for l in open(CL):
        q = l.rstrip("\n").split("\t"); z = "morceaux" if q[0] == "cut" else q[0] + " " + q[1]; c[z] = c.get(z, 0) + (int(q[1]) if q[0] == "cut" else 1)
    i = [int(l.split("\t")[1]) for l in open(IL) if l.count("\t") == 2]; x["cache"] = c; x["sources"] = (len(i), sum(i))
    print("         " + ", ".join(f"{z} {v}" for z, v in sorted(c.items())) + (f" ; {len(i)} imports de {sum(i) / len(i):.1f} modules en moyenne" if i else ""))
    R.write(json.dumps(x) + "\n"); R.flush(); print(f"{e:8} mur {x['mur']:6.2f} s  cpu {x['cpu']:6.1f} s  {x['g']:7.1f} G  autres {100 * x['autres']:.0f} %  {len([l for l in L if l[1] != 'lien'])} rustc : {' '.join(l[0] for l in L if l[9][:1] != '/')[:110]}", flush=True)
shutil.rmtree(S, True)
