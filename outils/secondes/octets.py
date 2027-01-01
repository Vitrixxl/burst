"""octets.py <chaîne> <projet> <commits…> : même source, même programme ? Après chaque vrai commit, le build avec le cache (rempli par les commits d'avant), puis toutes les crates de l'espace de travail recompilées au même endroit, cache vide :
chaque programme et chaque .rlib doit être le même, à l'octet près. Dit aussi combien d'unités sont coupées et de morceaux repris : sans reprise, l'essai ne prouve rien. ENVS="X=Y …" ; BANC=dossier des copies git."""
import collections, glob, hashlib, json, os, re, shutil, subprocess, sys, time
W = os.path.expanduser("~/.cache/rustc-rapide/tranches"); tc, projet, *etapes = sys.argv[1:]; B = f"{W}/tc/{tc}/bin"; C = json.load(open(W + "/projets.json"))[projet]; BANC = os.path.expanduser(os.environ.get("BANC", W + "/bench"))
S = f"{W}/octets/{projet}-{tc}"; T = S + "/t"; J = S + "/journal"; shutil.rmtree(S, True); os.makedirs(S + "/x"); cmd = C.get("commande", ["--release"]); profil = cmd[cmd.index("--profile") + 1] if "--profile" in cmd else "release"
subprocess.run(["git", "clone", "-q", f"{BANC}/{projet}", S + "/x/src-crate"], check=True); D = os.path.normpath(S + "/x/src-crate/" + C.get("sous", "."))
for q in C.get("voisins", []): os.path.exists(f"{BANC}/{q}") and not os.path.exists(f"{S}/x/{q}") and os.symlink(os.path.realpath(f"{BANC}/{q}"), f"{S}/x/{q}")
env = {k: v for k, v in os.environ.items() if not k.startswith(("CARGO", "RUST"))}
env.update(RUSTC=B + "/rustc", CARGO_BUILD_RUSTC_WRAPPER="", RUSTC_WRAPPER="", CARGO_TARGET_DIR=T, RUSTFLAGS="-Clinker-features=-lld --cap-lints=warn", CARGO_MAGASIN="0", CARGO_SEMIS="0", CARGO_TERM_COLOR="never", CARGO_BUILD_JOBS=os.environ.get("J", "5"), RUSTC_MODULE_CACHE_LOG=J, CARGO_PROFILE_RELEASE_LTO="false", CARGO_HOME=os.environ.get("CARGO_HOME", os.path.expanduser("~/.cargo")), **dict(x.split("=", 1) for x in os.environ.get("ENVS", "").split()))
if projet == "just": env["CARGO_PROFILE_RELEASE_CODEGEN_UNITS"] = "16"
def go():
    open(J, "w").close(); r = subprocess.run(["nice", "-n", "19", B + "/cargo", "build", *cmd], cwd=D, env=env, capture_output=True, text=True, errors="replace")
    if r.returncode: print("ÉCHEC", r.stderr[-1500:], flush=True); return None
    c = collections.Counter()
    for l in open(J): q = l.rstrip("\n").split("\t"); c["morceaux" if q[0] == "cut" else q[0] + " " + q[1]] += int(q[1]) if q[0] == "cut" else 1; c["coupées"] += q[0] == "cut"
    return c
locales = lambda: {re.sub("-", "_", m[1]) for f in glob.glob(D + "/**/Cargo.toml", recursive=True) if "/target/" not in f for m in re.finditer(r'(?m)^name *= *"([^"]+)"', open(f).read())}
def sorties():
    L = locales(); r = {}
    for f in glob.glob(f"{T}/{profil}/*") + glob.glob(f"{T}/{profil}/deps/*.rlib") + glob.glob(f"{T}/{profil}/build/*/*/out/*.rlib"):
        m = re.match(r"lib(.*?)(-[0-9a-f]+)?\.rlib$", os.path.basename(f))
        if os.path.isfile(f) and not f.endswith(".d") and (not f.endswith(".rlib") or m and m[1] in L): r[f[len(T):]] = hashlib.md5(open(f, "rb").read()).hexdigest()
    return r
def caches(de, vers):
    n = 0
    for r, ds, _ in os.walk(f"{T}/{profil}"):
        for d in list(ds):
            if d.startswith(de): os.rename(f"{r}/{d}", f"{r}/{vers}{d[len(de):]}"); ds.remove(d); n += 1
    return n
mal = faits = repris = 0
for e in etapes:
    subprocess.run(["git", "checkout", "-q", "--detach", "-f", e], cwd=D, check=True); a = time.time(); x = go()
    if x is None: continue
    A = sorties(); n = caches("modules-", "ecarte-"); time.sleep(1.1); subprocess.run("find . -name '*.rs' -not -path './target/*' -print0 | xargs -0 touch", shell=True, cwd=D); y = go(); Z = sorties()
    for r, ds, _ in os.walk(f"{T}/{profil}"):
        for d in list(ds):
            if d.startswith("modules-"): shutil.rmtree(f"{r}/{d}"); ds.remove(d)
    caches("ecarte-", "modules-"); d = [f for f in A if A[f] != Z.get(f)]; mal += bool(d) or y is None; faits += 1; repris += x["part found"] + x["before import found"]
    t = lambda c: f"{c['coupées']} unités coupées, morceaux {c['part found']} repris et {c['part made']} faits, unités reprises {c['before import found']} et {c['after import found']}"
    print(f"{e} : {len(A)} fichiers comparés, {len(d)} différents {d[:5]} | avec : {t(x)} | vide ({n} caches) : {t(y or collections.Counter())} | {time.time() - a:.0f} s", flush=True)
print(f"{projet} : {faits} versions, {mal} en écart, {repris} reprises en tout" + ("" if repris else " : RIEN N'A ÉTÉ REPRIS, l'essai ne prouve rien")); shutil.rmtree(S, True); sys.exit(bool(mal) or not faits or not repris)
