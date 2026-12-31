#!/usr/bin/env python3
"""compare.py <projet> <rustc[@cargo][:sans]> <rustc[@cargo][:sans]> [-j n] [--garde] : un build à froid de chaque, au même endroit ; mêmes octets et mêmes messages ? « :sans » coupe les métadonnées précoces.
Sort 1 au premier écart. Temps donnés pour information."""
import concurrent.futures as cf, hashlib, json, os, re, shutil, subprocess, sys, time
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); a = sys.argv[1:]; j = a[a.index("-j") + 1] if "-j" in a else None; p, *cs = [x for i, x in enumerate(a) if not x.startswith("-") and (i == 0 or a[i - 1] != "-j")]
P = json.load(open(R + "/projets.json"))[p]; T = f"{R}/target/compare-{p}"; HASARD = re.compile(rb"\.[0-9a-z]{7}(?=\.rcgu\.o)")
nom = lambda f: HASARD.sub(b"", f.encode()).decode()
def membres(b):  # archive ar : (nom, contenu)
    assert b[:8] == b"!<arch>\n"; i = 8; longs = b""
    while i < len(b):
        n = b[i:i + 16].decode().strip(); t = int(b[i + 48:i + 58]); d = b[i + 60:i + 60 + t]; i += 60 + t + (t & 1)
        if n == "//": longs = d; continue
        if n in ("/", "/SYM64/"): continue
        if n[0] == "/" and n[1:].isdigit(): n = longs[int(n[1:]):].split(b"/\n")[0].decode()
        yield n.rstrip("/"), d
def empreinte(f):
    b = open(f, "rb").read(); h = lambda x: hashlib.sha256(x).hexdigest()[:16]
    if f.endswith(".rlib"): return str(sorted((nom(n), h(d)) for n, d in membres(b) if n != "lib.rmeta-link"))
    return h(b if f.endswith((".rmeta", ".o", ".a")) else HASARD.sub(b".xxxxxxx", b))
def un(c):
    c, _, sans = c.partition(":"); c, _, cg = c.partition("@"); shutil.rmtree(T, ignore_errors=True); tc = f"{R}/tc/{c}"; cg = f"{R}/tc/{cg or c}/bin/cargo"
    env = {**os.environ, "CARGO_TARGET_DIR": T, "RUSTC": tc + "/bin/rustc", "RUSTFLAGS": "-Clinker-features=-lld", "CARGO_MAGASIN": "0", "CARGO_SEMIS": "0", "CARGO_NET_OFFLINE": "true", "CARGO_BUILD_RUSTC_WRAPPER": "", "CARGO_EARLY_INTERFACES": "0" if sans else "1"}
    if os.path.exists(tc + "/lib/libgit2.so.1.9"): env["LD_LIBRARY_PATH"] = tc + "/lib"
    t = time.time(); q = subprocess.run([cg, "check" if "--check" in a else "build", *(["--release"] if "--release" in a else []), *(["-j", j] if j else [])], cwd=f"{R}/bench/{P['dir']}", env=env, capture_output=True, text=True); t = time.time() - t
    if q.returncode: print(f"ÉCHEC {c}\n" + q.stderr[-6000:]); sys.exit(2)
    F = [d + "/" + f for d, s, fs in os.walk(T) if "/incremental" not in d for f in fs if re.search(r"\.(rlib|rmeta|so|a|o)$", f) or (os.access(d + "/" + f, os.X_OK) and "." not in f)]
    with cf.ThreadPoolExecutor(6) as e: h = dict(zip([nom(os.path.relpath(f, T)) for f in F], e.map(empreinte, F)))
    m = sorted(l for l in q.stderr.splitlines() if not re.match(r"\s*(Finished|Blocking)", l)); return h, m, t
(A, ma, ta), (B, mb, tb) = un(cs[0]), un(cs[1]); D = [f for f in sorted(set(A) | set(B)) if A.get(f) != B.get(f)]
print(f"{p} : {cs[0]} {ta:.1f} s, {cs[1]} {tb:.1f} s ; {len(A)} fichiers, {len(D)} différents ; messages {'identiques' if ma == mb else 'DIFFÉRENTS'} ({len(ma)} lignes)"); print("\n".join("  " + d for d in D[:20]))
if ma != mb: print("\n".join(sorted(set(ma) ^ set(mb))[:20]))
if "--garde" not in a: shutil.rmtree(T, ignore_errors=True)
sys.exit(bool(D) or ma != mb)
