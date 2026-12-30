#!/usr/bin/env python3
"""fils.py <chaîne> [-j tâches] [-f fils] [-n un sur n] [motif] : chaque programme de tests/ui et de essai/faux, compilé avec un fil puis avec le
frontal spéculatif, doit donner exactement la même chose : code de sortie, messages et leur ordre, octets du rmeta et du rlib. Un blocage est un échec.
Les directives des essais officiels ne servent qu'à l'édition et aux drapeaux : ce qui compte est la comparaison, pas que le programme compile."""
import argparse, concurrent.futures as cf, hashlib, os, re, shutil, subprocess, sys, tempfile
R = os.path.expanduser("~/.cache/rustc-rapide")
a = argparse.ArgumentParser(); a.add_argument("chaine"); a.add_argument("motif", nargs="?", default=""); a.add_argument("-j", type=int, default=6)
a.add_argument("-f", default="4"); a.add_argument("-n", type=int, default=1); a.add_argument("-v", action="store_true")
a.add_argument("--suite", action="store_true", help="builds successifs : le premier avec le frontal spéculatif, puis une ligne de plus en tête et un seul fil, puis la même chose dans l'autre sens ; chacun doit donner ce que donne un build à froid"); o = a.parse_args()
UI = R + "/src/rustc-1.100.1-src/tests/ui"; RUSTC = f"{R}/tc/{o.chaine}/bin/rustc"; S = tempfile.mkdtemp(prefix="fils-", dir="/dev/shm" if os.path.isdir("/dev/shm") else None)
def drapeaux(t):
    e = re.search(r"^//@ ?edition: ?(\d+)", t, re.M); f = [f"--edition={e[1]}"] if e else []
    for m in re.finditer(r"^//@ ?compile-flags: ?(.*)$", t, re.M): f += m[1].split()
    # Ce qui écrit ailleurs, change le frontal, ou dépend de la machine n'a rien à faire ici
    interdit = ("-o", "--out-dir", "--emit", "-Zthreads", "--jobs", "-Zself-profile", "-Zdump", "-Ztime", "-Cincremental", "--print", "-Ztreat-err", "-Zunpretty", "--target", "-Zmir-opt", "-Zui-testing")
    return None if any(x.startswith(interdit) for x in f) or "$" in " ".join(f) or "{{" in " ".join(f) else f
def un(rustc_fils, src, f, d, inc):
    shutil.rmtree(d, ignore_errors=True); os.makedirs(d); env = {k: v for k, v in os.environ.items() if k not in ("RUSTC_JOBS_FRONTEND",)}
    env.update(RUSTC_BOOTSTRAP="1", RUST_BACKTRACE="0", RUSTC_ICE="0"); 
    if rustc_fils != "1": env["RUSTC_JOBS_FRONTEND"] = rustc_fils
    x = [RUSTC, src, "--crate-name=essai", "--error-format=json", "--json=diagnostic-rendered-ansi", "--out-dir=" + d, "-Cembed-bitcode=no", *f]
    if "--crate-type" not in " ".join(f): x += ["--crate-type=lib"]
    x += ["--emit=metadata,link", f"-Cincremental={d}/inc"] if inc else ["--emit=metadata"]
    try: r = subprocess.run(x, capture_output=True, env=env, timeout=40, cwd=d)
    except subprocess.TimeoutExpired: return ("BLOQUÉ",)
    s = r.stderr.replace(d.encode(), b"D"); s = re.sub(rb"thread 'rustc' \(\d+\)", b"thread", s); s = re.sub("(?:─*)alloc\\d+(?:\\+0x[0-9a-f]+)?(?:─*)".encode(), b"alloc", s); s = re.sub(rb"essai\.[0-9a-z]+-cgu", b"cgu", s)
    h = [hashlib.md5(open(p, "rb").read()).hexdigest() for n in sorted(os.listdir(d)) if n.endswith(".rmeta") for p in [f"{d}/{n}"]]
    if inc:
        l = [n for n in os.listdir(d) if n.endswith(".rlib")]
        if l: h.append(subprocess.run([sys.executable, R + "/outils-inc/objets.py", d + "/" + l[0]], capture_output=True, text=True).stdout)
    shutil.rmtree(d, ignore_errors=True); return (r.returncode, s, r.stdout, h)
def suite(i, src, t, f):
    """Les builds successifs d'un même programme, contre un build à froid des mêmes sources avec un fil."""
    D = f"{S}/{i}-s"; shutil.rmtree(D, ignore_errors=True); os.makedirs(D + "/sortie"); n = D + "/essai.rs"; r = ("ok", src, None, 0, None)
    def go(fils, inc):
        d = D + "/sortie"; [os.unlink(f"{d}/{x}") for x in os.listdir(d)]
        env = {k: v for k, v in os.environ.items() if k != "RUSTC_JOBS_FRONTEND"}; env.update(RUSTC_BOOTSTRAP="1", RUST_BACKTRACE="1", RUSTC_ICE="0", RUSTC_JOBS_FRONTEND=fils)
        x = [RUSTC, n, "--crate-name=essai", "--error-format=json", "--json=diagnostic-rendered-ansi", "--out-dir=" + d, "-Cembed-bitcode=no", *f, *([] if "--crate-type" in " ".join(f) else ["--crate-type=lib"]), "--emit=metadata,link", f"-Cincremental={D}/{inc}"]
        try: q = subprocess.run(x, capture_output=True, env=env, timeout=60, cwd=D)
        except subprocess.TimeoutExpired: return ("BLOQUÉ",)
        l = [x for x in os.listdir(d) if x.endswith(".rlib")]; m = re.sub(rb"essai\.[0-9a-z]+-cgu", b"cgu", re.sub(rb"thread 'rustc' \(\d+\)", b"thread", q.stderr))
        return (q.returncode, m, q.stdout, subprocess.run([sys.executable, R + "/outils-inc/objets.py", d + "/" + l[0]], capture_output=True, text=True).stdout if l else "")
    try:
        for tour, (texte, fils) in enumerate([(t, o.f), ("\n" + t, "1"), (t, o.f), ("\n\n" + t, o.f), ("\n" + t, "1")]):
            open(n, "w").write(texte); y = go(fils, "inc")
            if tour == 0 and y[0] != 0: return r
            if tour == 0: continue
            shutil.rmtree(D + "/froid", ignore_errors=True); x = go("1", "froid")
            if x != y: return ("DIFFÉRENT", src, f"session {tour + 1}, {fils} fil(s)", x, y)
    finally: shutil.rmtree(D, ignore_errors=True)
    return r
def cas(k):
    i, src = k
    try: t = open(src, errors="strict").read()
    except (UnicodeDecodeError, OSError): return None
    if re.search(r"^//@ ?(\[\w+\] ?)?(ignore-test|aux-build|proc-macro|aux-crate|needs-asm|only-)", t, re.M): return None
    f = drapeaux(t)
    if f is None: return None
    if o.suite: return suite(i, src, t, f)
    for inc in (False, True):
        d = f"{S}/{i}-{int(inc)}"; x = un("1", src, f, d, inc); y = un(o.f, src, f, d, inc)
        if x != y:
            # Pas de reproche si un seul fil ne donne déjà pas deux fois la même chose
            if y != ("BLOQUÉ",) and un("1", src, f, d, inc) != x: return ("instable", src, inc, None, None)
            return ("DIFFÉRENT", src, inc, x, y)
    return ("ok", src, None, x[0], None)
L = [R + "/essai/faux/" + n for n in os.listdir(R + "/essai/faux") if n.endswith(".rs")]
for d, _, n in os.walk(UI):
    if "/auxiliary" not in d: L += [d + "/" + x for x in n if x.endswith(".rs")]
L = sorted(x for x in L if o.motif in x)[::o.n]; N = {"ok": 0, "instable": 0, "DIFFÉRENT": 0}; E = 0
with cf.ThreadPoolExecutor(o.j) as e:
    for r in e.map(cas, enumerate(L)):
        if r is None: continue
        N[r[0]] += 1; E += r[0] == "ok" and r[3] != 0
        if r[0] == "DIFFÉRENT":
            x, y = r[3], r[4]; print("DIFFÉRENT", r[1].replace(UI, ""), r[2] if isinstance(r[2], str) else "incrémental" if r[2] else "metadata", "BLOQUÉ" if y == ("BLOQUÉ",) or x == ("BLOQUÉ",) else [n for n, p, q in zip(("code", "messages", "sortie", "octets"), x, y) if p != q], flush=True)
            if o.v and len(y) > 1: print("--- 1 fil\n", x[0], x[1].decode(errors="replace")[:3000], "\n--- plusieurs\n", y[0], y[1].decode(errors="replace")[:3000])
shutil.rmtree(S, ignore_errors=True)
print(f"{o.chaine}, 1 fil contre {o.f} : {N['ok']} identiques (dont {E} qui ne compilent pas), {N['DIFFÉRENT']} différents, {N['instable']} déjà instables avec un fil, sur {len(L)} fichiers"); sys.exit(N["DIFFÉRENT"] > 0 or N["ok"] == 0)
