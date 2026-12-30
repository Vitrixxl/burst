#!/usr/bin/env python3
"""projet.py <chaîne> <projet> [build|check] [fils] : toutes les crates d'un vrai projet, compilées à froid au même endroit avec 1 puis n fils ; mêmes octets pour chaque bibliothèque, métadonnées et exécutable ?"""
import sys, os, json, subprocess, hashlib, shutil, re, collections
R = os.path.expanduser("~/.cache/rustc-rapide"); c, p = sys.argv[1:3]; quoi = sys.argv[3] if len(sys.argv) > 3 else "build"; n = sys.argv[4] if len(sys.argv) > 4 else "6"
P = json.load(open(R + "/projets.json"))[p]; T = f"{R}/target/projet-{c}-{p}"; H = []
HASARD = re.compile(rb"\.[0-9a-z]{7}(?=\.rcgu\.o)")  # le mot tiré au hasard dans le nom des objets d'une crate incrémentale
def nom(f): return HASARD.sub(b"", f.encode()).decode()
def empreinte(f):
    b = open(f, "rb").read()
    if not f.endswith(".rlib"): return hashlib.sha256(b if f.endswith((".rmeta", ".o", ".a")) else HASARD.sub(b".xxxxxxx", b)).hexdigest()
    # Membres d'une archive, sans la table des noms ni la liste des objets ; dans l'ordre de leur contenu, qui suit sinon celui des noms
    w = f + ".d"; os.makedirs(w); subprocess.run(["ar", "x", f], cwd=w, check=True)
    r = sorted((nom(x), hashlib.sha256(open(f"{w}/{x}", "rb").read()).hexdigest()) for x in os.listdir(w) if x != "lib.rmeta-link"); shutil.rmtree(w); return str(r)
def un(j):
    shutil.rmtree(T, ignore_errors=True)
    env = {**os.environ, "CARGO_TARGET_DIR": T, "RUSTC": f"{R}/tc/{c}/bin/rustc", "RUSTFLAGS": "-Clinker-features=-lld", "RUSTC_JOBS_FRONTEND": j, "CARGO_MAGASIN": "0", "CARGO_SEMIS": "0", "CARGO_NET_OFFLINE": "true", "CARGO_BUILD_RUSTC_WRAPPER": ""}
    q = subprocess.run([f"{R}/tc/{c}/bin/cargo", quoi, *P["args"]], cwd=f"{R}/bench/{P['dir']}", env=env, capture_output=True, text=True); assert q.returncode == 0, q.stderr[-1500:]
    h = {}
    for d, s, F in os.walk(T):
        if "incremental" in s: s.remove("incremental")
        for f in F:
            if re.search(r"\.(rlib|rmeta|so|a|o)$", f) or (os.access(d + "/" + f, os.X_OK) and "." not in f): h[nom(os.path.relpath(d + "/" + f, T))] = empreinte(d + "/" + f)
    m = sorted(re.sub(r" in [\d.]+s", "", l) for l in q.stderr.splitlines() if not re.match(r"\s*(Compiling|Checking|Fresh|Finished|Dirty|Running)", l))
    return h, m
A, ma = un("1"); B, mb = un(n); D = [f for f in sorted(set(A) | set(B)) if A.get(f) != B.get(f)]
print(f"{c} {p} {quoi}, 1 fil contre {n} : {len(A)} fichiers, {len(D)} différents ; messages {'identiques' if ma == mb else 'DIFFÉRENTS'}"); print("\n".join("  " + d for d in D[:15])); shutil.rmtree(T)
