#!/usr/bin/env python3
"""suite.py <chaîne> <projet> <étapes…> : build --release après chaque modification (C constante, E ligne, F fonction de plus, R ligne vide, ou un commit) : temps, CPU, instructions, et ce que le cache des
unités a rendu. VERIF=1 : après chaque étape, toutes les crates de l'espace de travail sont recompilées avec un cache vide, au même endroit, et chaque programme et chaque .rlib doit être le même, à l'octet près.
SANS=1 : sans cache. UNITES=n : codegen-units. LTO=fat|thin, ou « projet » pour garder le profil du projet. FROID=1 : dossier neuf. NOM=… ENVS="X=Y …"."""
import collections, glob, hashlib, os, re, shutil, subprocess, sys, time
P = os.environ.get("PARTAGE") or os.path.expanduser("~/.cache/rustc-partage"); tc, projet, *etapes = sys.argv[1:]; B = f"{P}/tc/{tc}/bin"; nom = os.environ.get("NOM", "s"); S = f"{P}/target/{projet}-{tc}-{nom}"; D = S + "/src"; T = S + "/t"; J = f"/tmp/cache-{os.getpid()}.log"
MOD = {"hub": "crates/coeur/src/commandes.rs", "hub-git": "crates/coeur/src/commandes.rs", "fleet": "src/routes/projects.rs", "ripgrep": "crates/core/main.rs", "just": "src/run.rs"}
CONF = {"just": ["--config", "profile.release.lto=false", "--config", "profile.release.codegen-units=16"]}.get(projet, [])
if os.environ.get("LTO"): CONF = [] if os.environ["LTO"] == "projet" else ["--config", f'profile.release.lto="{os.environ["LTO"]}"']
if os.environ.get("UNITES"): CONF = CONF[:2] + ["--config", "profile.release.codegen-units=" + os.environ["UNITES"]]
if os.environ.get("FROID") or not os.path.isdir(D): shutil.rmtree(S, ignore_errors=True); os.makedirs(S); shutil.copytree(f"{P}/bench/{projet}", D, symlinks=True)
if projet == "fleet" and not os.path.exists(S + "/api"): os.symlink(f"{P}/bench/api", S + "/api")  # lu par des include_str!
env = {k: v for k, v in os.environ.items() if not k.startswith(("CARGO", "RUST"))}
env.update(RUSTC=B + "/rustc", CARGO_BUILD_RUSTC_WRAPPER="", CARGO_TARGET_DIR=T, RUSTFLAGS="-Clinker-features=-lld --cap-lints=warn", CARGO_MAGASIN="0", CARGO_SEMIS="0", CARGO_TERM_COLOR="never", CARGO_BUILD_JOBS="6", RUSTC_MODULE_CACHE_LOG=J, CARGO_RELEASE_GRAPH="0", **dict(x.split("=", 1) for x in os.environ.get("ENVS", "").split()))
if os.environ.get("SANS"): env["CARGO_MODULE_CACHE"] = "0"
k = int(time.time()) % 10**8 + 10**8; lignes = [f"std::hint::black_box({k}u64);"]; vide = 0
def edite():
    f = f"{D}/{MOD[projet]}"; s = open(f).read(); s = re.sub(r"\n    [^\n]*// banc", "", s); s = re.sub(r"\n#\[inline\(never\)\]\nfn neuve_.*?\n\} // banc-fin", "", s, flags=re.S).rstrip("\n") + "\n"; m = re.search(r"\n(?:pub(?:\([a-z]+\))? )?(?:async )?fn [^\n;]*\{\n", s); p = m.end() - 1
    s = s[:p] + "".join("\n    " + y + " // banc" for y in lignes) + s[p:] + "".join(f"\n#[inline(never)]\nfn neuve_{n}(x: u64) -> String {{\n    format!(\"{{}}-{{x}}\", {n}u64 ^ x)\n}} // banc-fin" for n in re.findall(r"neuve_(\d+)", " ".join(lignes))) + "\n" * (1 + vide); open(f, "w").write(s)
def go(**e):
    open(J, "w").close(); r = subprocess.run([P + "/outils/compte", "nice", "-n", "19", B + "/cargo", "build", "--release", *CONF], cwd=D, env={**env, **e}, capture_output=True, text=True); m = re.search(r"COMPTE ([\d.]+) Gi\s+mur ([\d.]+) s\s+cpu ([\d.]+)", r.stderr)
    if r.returncode: sys.exit("ÉCHEC " + r.stderr[-2500:])
    for x in sorted(set(re.sub(r"^.*?(not spared|spared|linked again|refused): ", r"\1 : ", l)[:330] for l in r.stderr.splitlines() if re.search(r"(spared|linked again|refused): ", l))): print("      ", re.sub(r"/home\S*/build/", "", x))
    return float(m[1]), float(m[2]), float(m[3]), [l.split("\t") for l in open(J)], re.findall(r"Compiling (\S+)", r.stderr)
locales = lambda: {os.path.basename(os.path.dirname(f)).replace("-", "_") for f in glob.glob(D + "/**/Cargo.toml", recursive=True)}
def empreinte(f):
    """Un programme tout entier ; d'un .rlib, tous ses objets, mais pas ses métadonnées ni l'index : avec un graphe, leurs octets dépendent du passé, pas leur contenu"""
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
    r = {}
    for f in glob.glob(T + "/release/*") + glob.glob(T + "/release/build/*/*/out/*.rlib"):
        if os.path.isfile(f) and not f.endswith(".d") and (not f.endswith(".rlib") or re.match(r"lib(.*?)(-[0-9a-f]+)?\.rlib$", os.path.basename(f))[1] in LOC): r[f[len(T):]] = empreinte(f)
    return r
mal = 0
for e in ["-"] + etapes:
    k += 1
    if e == "C": lignes[0] = f"std::hint::black_box({k}u64);"
    elif e == "E": lignes.append(f"std::hint::black_box({k}u64);")
    elif e == "F": lignes.append(f"std::hint::black_box(neuve_{k}({k}));")
    elif e == "R": vide += 1
    elif e != "-": subprocess.run(["git", "checkout", "-q", "-f", e], cwd=D, check=True)
    if e in "-CEFR" and not os.environ.get("COMMITS"): edite()
    g, mur, cpu, l, faites = go(); c = collections.Counter((x[0], x[1]) for x in l); f = lambda s: f"{c[s, 'found']}/{c[s, 'found'] + c[s, 'made']}"
    if os.environ.get("GARDE"): os.makedirs(os.environ["GARDE"], exist_ok=True); [shutil.copy(x, os.environ["GARDE"] + f"/{e}") for x in [T + "/release/" + {"ripgrep": "rg"}.get(projet, projet)]]
    ap = c["after import", "found"] + c["before import", "found"]; print(f"{e:8} {g:8.1f} G  mur {mur:6.2f} s  cpu {cpu:7.1f} s  1er passage repris {f('optimized')}, 2nd {ap}/{ap + c['after import', 'made']} (dont {c['before import', 'found']} sans importer), par le graphe {c['graph', 'found'] + c['unit', 'found']}   {' '.join(faites)[:90]}", flush=True)
    if os.environ.get("VERIF"):
        def caches(de, vers):
            for d in glob.glob(T + f"/release/**/{de}*", recursive=True):
                if os.path.isdir(d) and os.path.basename(d).startswith(de): os.rename(d, os.path.dirname(d) + "/" + vers + os.path.basename(d)[len(de):])
        touche = lambda: subprocess.run("find . -name '*.rs' -not -path './target/*' | xargs touch", shell=True, cwd=D)
        LOC = locales(); a = sorties(); caches("modules-", "ecarte-"); touche(); x = go(); b = sorties(); subprocess.run(f"find {T}/release -name 'modules-*' -prune -exec rm -r {{}} +", shell=True); caches("ecarte-", "modules-"); d = [f for f in a if a[f] != b.get(f)]; mal += bool(d)
        print(f"         {len(a)} fichiers comparés à ceux d'un cache vide ({x[0]:.0f} G, {sum(l[1] == 'found' for l in x[3])} repris), {len(d)} différents {d[:6]}", flush=True)
os.path.exists(J) and os.unlink(J); du = subprocess.run(f"du -sch {T}/release/build/*/*/fingerprint/modules-* {T}/release/.fingerprint/*/modules-* 2>/dev/null | tail -1", shell=True, capture_output=True, text=True).stdout.split(); print("place du cache :", du[:1], "" if not os.environ.get("VERIF") else f"; {mal} étapes en écart"); sys.exit(bool(mal))
