#!/usr/bin/env python3
"""historique.py <chaîne> <projet> <graine> <étapes> <commits…> : builds --release dont le passé est tiré au hasard : commits dans le désordre, builds tués net, autre rustc (AUTRE=<chaîne>), réglages changés puis remis,
morceaux du cache effacés. Après chaque étape, chaque programme et chaque .rlib (sans ses métadonnées) doit être celui d'un build sans graphe et au cache vide du même commit, à l'octet près, fait au même endroit."""
import collections, glob, hashlib, os, random, re, shutil, signal, subprocess, sys, time
P = os.environ["PARTAGE"]; tc, projet, graine, etapes, *commits = sys.argv[1:]; A = random.Random(int(graine)); S = f"{P}/target/h-{projet}-{tc}-{graine}"; D = S + "/src"; T = S + "/t"; J = f"/tmp/histo-{os.getpid()}.log"
if commits[:1] == ["modifs"]:
    # Pas de commits : on en fabrique, chacun change un à quatre fichiers au hasard (ligne dans une fonction, fonction déplacée en fin de fichier, lignes vides, commentaire en tête, fonction de plus)
    nombre = int(commits[1]); M = random.Random(1000 + int(graine)); g = lambda *a: subprocess.run(["git", "-c", "user.name=x", "-c", "user.email=x@x", *a], cwd=f"{P}/target/h-{projet}-{tc}-{graine}/src", check=True, capture_output=True, text=True).stdout.strip()
CONF = {"just": ["--config", "profile.release.lto=false", "--config", "profile.release.codegen-units=16"]}.get(projet, [])
libre = int(re.search(r"MemAvailable:\s+(\d+)", open("/proc/meminfo").read())[1]) >> 20
if projet == "fleet" and libre < 10: sys.exit(f"{libre} Go libres : la grosse crate en demande 5, et il doit en rester 4. Reporté")
shutil.rmtree(S, ignore_errors=True); os.makedirs(S); shutil.copytree(f"{P}/bench/{projet}", D, symlinks=True); autre = os.environ.get("AUTRE")
if commits[:1] == ["modifs"]:
    shutil.rmtree(D + "/.git", ignore_errors=True); g("init", "-q"); g("add", "-A", "-f"); g("commit", "-q", "-m", "0"); commits = [g("rev-parse", "HEAD")]; F = re.compile(r"\n(?:pub(?:\([a-z]+\))? )?(?:async )?fn [^\n;{]*\{\n")
    for k in range(1, nombre):
        L = [f for f in glob.glob(D + "/src/**/*.rs", recursive=True) if F.search(open(f).read())]; dits = []
        for f in M.sample(L, M.randint(1, 4)):
            t = open(f).read(); m = M.choice(list(F.finditer(t))); q = M.choice(["ligne", "ligne", "ligne", "vides", "tête", "fonction"])
            if q == "ligne": t = t[:m.end()] + f"    std::hint::black_box({k * 1000 + M.randrange(999)}u64);\n" + t[m.end():]
            elif q == "vides": t = t[:m.start()] + "\n" * M.randint(1, 5) + t[m.start():]
            elif q == "tête": t = f"// {k}\n" * M.randint(1, 3) + t
            else: t = t.rstrip("\n") + f"\n\n#[inline(never)]\npub fn neuve_{k}_{M.randrange(10 ** 6)}(x: u64) -> String {{\n    format!(\"{{}}-{{x}}\", {k}u64 ^ x)\n}}\n"
            open(f, "w").write(t); dits.append(f"{os.path.relpath(f, D + '/src')} {q}")
        g("commit", "-q", "-a", "-m", ", ".join(dits)); commits.append(g("rev-parse", "HEAD"))
if projet == "fleet" and not os.path.exists(S + "/api"): os.symlink(f"{P}/bench/api", S + "/api")
env = {k: v for k, v in os.environ.items() if not k.startswith(("CARGO", "RUST"))}
env.update(RUSTC=f"{P}/tc/{tc}/bin/rustc", CARGO_BUILD_RUSTC_WRAPPER="", CARGO_TARGET_DIR=T, RUSTFLAGS="-Clinker-features=-lld --cap-lints=warn", CARGO_MAGASIN="0", CARGO_SEMIS="0", CARGO_TERM_COLOR="never", CARGO_BUILD_JOBS=str(min(int(os.environ.get("JOBS", "4")), int(os.environ.get("FILS_MAX", "4")))), CARGO_RELEASE_GRAPH="0", RUSTC_MODULE_CACHE_LOG=J)
env.setdefault("RUSTC_GRAPH_FREE", "3000")  # en Mo : sinon, sur un disque presque plein, la limite commune efface les graphes et l'essai ne les traverse pas
if os.environ.get("DEBUG"): env["CARGO_PROFILE_RELEASE_DEBUG"] = os.environ["DEBUG"]
# Le numéro du commit, que des scripts de build mettent dans le programme, n'est relu que quand Cargo relance ces scripts, avec le Cargo officiel aussi : il serait celui d'un commit d'avant
os.makedirs(S + "/faux"); open(S + "/faux/git", "w").write("#!/bin/sh\necho 0123456789\n"); os.chmod(S + "/faux/git", 0o755); env["PATH"] = S + "/faux:" + env["PATH"]
G = {"RUSTC_RELEASE_GRAPH": "1", "CARGO_RELEASE_GRAPH": "1"}
def go(quoi="build", tue=None, conf=(), **e):
    open(J, "w").close(); t = time.time(); p = subprocess.Popen(["nice", "-n", "19", f"{P}/tc/{tc}/bin/cargo", quoi, "--release", *CONF, *conf], cwd=D, env={**env, **e}, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, process_group=0)
    try: err = p.communicate(timeout=tue)[1]
    except subprocess.TimeoutExpired: os.killpg(p.pid, signal.SIGKILL); p.communicate(); return None
    if p.returncode: sys.exit("ÉCHEC " + err[-3000:])
    if re.search("internal compiler error|panicked at", err): sys.exit("ICE " + err[-3000:])
    return time.time() - t, collections.Counter(tuple(l.split("\t")[:2]) for l in open(J))
def paquets():
    r = {}
    for f in glob.glob(D + "/**/Cargo.toml", recursive=True):
        m = re.search(r'^\[package\][^\[]*?^name\s*=\s*"([^"]+)"', open(f).read(), re.S | re.M)
        if m: r[m[1]] = 1
    return set(r)
def empreinte(f):
    b = open(f, "rb").read(); h = hashlib.md5()
    if not b.startswith(b"!<arch>\n"): return hashlib.md5(b).hexdigest()
    i = 8; noms = b""
    while i < len(b):
        n, t = b[i:i + 16].rstrip(), int(b[i + 48:i + 58]); d = b[i + 60:i + 60 + t]; i += 60 + t + t % 2
        if n == b"//": noms = d
        elif n != b"/":
            if n.startswith(b"/"): n = noms[int(n[1:]):].split(b"/\n")[0]
            if b"lib.rmeta" not in n: h.update(n + b"\0" + d)
    return h.hexdigest()
def sorties():
    """Ce que le dernier build a donné : les programmes, et les .rlib dont ils sont faits (les dossiers gardent ceux des commits d'avant)"""
    loc = paquets(); r = {}
    for f in glob.glob(T + "/release/*"):
        if os.path.isfile(f) and not f.endswith((".d", ".lock")): r[f[len(T):]] = empreinte(f)
    for n in loc:
        fs = sorted(glob.glob(f"{T}/release/build/{n}/*/out/*.rlib"), key=os.path.getmtime)
        for f in fs: r[f[len(T):]] = empreinte(f)
    return r
refs = {}
def reference(c):
    if c not in refs:
        os.path.isdir(T) and os.rename(T, S + "/t-passe"); os.path.isdir(S + "/t-ref") and os.rename(S + "/t-ref", T)
        for n in paquets(): shutil.rmtree(f"{T}/release/build/{n}", ignore_errors=True)
        x = go(); refs[c] = sorties(), x[0]; os.rename(T, S + "/t-ref"); os.path.isdir(S + "/t-passe") and os.rename(S + "/t-passe", T)
    return refs[c]
def va(c): subprocess.run(["git", "checkout", "-q", "-f", c], cwd=D, check=True)
i = A.randrange(len(commits)); va(commits[i]); mal = tues = unites = 0; duree = reference(commits[i])[1]; comparés = 0
# Les mêmes dépendances, déjà compilées, des deux côtés : avec le rustc officiel aussi, certaines ne sont jamais deux fois pareilles (une macro procédurale qui parcourt une HashMap)
subprocess.run(["cp", "-a", "--reflink=auto", S + "/t-ref", T], check=True); [shutil.rmtree(f"{T}/release/build/{n}", ignore_errors=True) for n in paquets()]
for n in range(int(etapes)):
    fait = []
    for _ in range(A.choice([0, 0, 1, 1, 2])):
        a = A.choice(["tue"] * 4 + ["marques", "sans graphe", "check", "test", "unités", "debug", "efface"] + ["autre"] * 2 * bool(autre)); j = A.choice([x for x in range(len(commits)) if x != i]) if a == "tue" or A.random() < .5 else i; va(commits[j])
        if a == "tue": s = .15 * (min(duree, 12) / .15) ** A.random(); r = go(tue=s, **G); tues += r is None; a += f" {s:.1f} s" + " (fini avant)" * (r is not None)
        elif a == "marques":
            go(RUSTC_MODULE_CACHE_PLAIN="1", **G)  # un réglage que Cargo ne connaît pas : sans nouvelle date, il laisserait ce programme-là en place
            for f in glob.glob(D + "/**/*.rs", recursive=True): os.utime(f)
        elif a == "sans graphe": go()
        elif a == "check": go("check", **G)
        elif a == "test": go("test", conf=["--no-run"], **G)
        elif a == "unités": go(CARGO_PROFILE_RELEASE_CODEGEN_UNITS="5", **G)
        elif a == "debug": go(CARGO_PROFILE_RELEASE_DEBUG="0" if os.environ.get("DEBUG") else "1", **G)
        elif a == "autre": go(RUSTC=f"{P}/tc/{autre}/bin/rustc", **G)
        elif a == "efface":
            fs = [f for f in glob.glob(T + "/release/**/modules-*/**", recursive=True) if os.path.isfile(f)]; A.shuffle(fs)
            for f in fs[:max(1, len(fs) // A.choice([2, 10, 100]))]: os.unlink(f)
        fait.append(f"{a}@{j}")
    i = A.choice([i, max(0, i - 1), min(len(commits) - 1, i + 1), A.randrange(len(commits))]); va(commits[i])
    t, l = go(**G); u = l["graph", "found"] + l["unit", "found"]; unites += u; a = sorties(); b = reference(commits[i])[0]; d = [f for f in b if a.get(f) != b[f]]; mal += bool(d); comparés += len(b)
    print(f"{n + 1:3} commit {i}, {t:5.1f} s (à froid {refs[commits[i]][1]:5.1f}), {u} unités par le graphe, {l['optimized', 'made']} optimisées ; avant : {', '.join(fait) or 'rien'} ; {len(b)} fichiers, {len(d)} différents {d[:4]}", flush=True)
    if d:
        os.makedirs(S + "/ecarts", exist_ok=True)
        for f in d[:6]:
            if os.path.exists(T + f): shutil.copy(T + f, f"{S}/ecarts/{n + 1}-{os.path.basename(f)}-passe")
print(f"graine {graine} : {etapes} étapes, {tues} builds tués, {unites} unités reprises par le graphe, {comparés} fichiers comparés, {mal} étapes en écart" + " ; RIEN REPRIS, l'essai ne prouve rien" * (not unites)); os.unlink(J); mal or shutil.rmtree(S); sys.exit(bool(mal or not unites))
