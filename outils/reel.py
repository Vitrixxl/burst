#!/usr/bin/env python3
"""reel.py <projet> <chaîne...> : comme chez l'utilisateur : son ~/.cargo/config.toml (sccache, mold), dans un CARGO_HOME à part. Une chaîne suivie de « -sans » : sans rustc-wrapper.
1. dossier neuf, rien nulle part (sccache et magasin vides) ; 2. même projet dans un autre dossier, caches pleins ; 3. trois modifications ; 4. check puis trois modifications"""
import sys, os, json, subprocess, shutil, re, time, resource
R = os.path.expanduser("~/.cache/rustc-rapide"); H = os.path.expanduser("~/.cargo"); p = sys.argv[1]; P = json.load(open(R + "/projets.json"))[p]; src = f"{R}/bench/{P['dir']}"
def modif(d, n):
    f = d + "/" + P["edit"]; s = open(f).read(); s = re.sub(r"\n    std::hint::black_box\(\d+u64\); // banc", "", s); m = re.search(r"\n(?:pub(?:\([a-z]+\))? )?(?:async )?fn [^\n;]*\{\n", s)
    open(f, "w").write(s[:m.end()-1] + f"\n    std::hint::black_box({n}u64); // banc" + s[m.end()-1:])
for c in sys.argv[2:]:
    t = c.removesuffix("-sans"); W = f"{R}/target/reel"; shutil.rmtree(W, ignore_errors=True); os.makedirs(W + "/cargo"); conf = open(H + "/config.toml").read()
    if c.endswith("-sans"): conf = re.sub(r'(?m)^rustc-wrapper.*$', "", conf)
    open(W + "/cargo/config.toml", "w").write(conf)
    for x in ("registry", "git"):
        if os.path.exists(f"{H}/{x}"): os.symlink(f"{H}/{x}", f"{W}/cargo/{x}")
    env = {k: v for k, v in os.environ.items() if not k.startswith(("CARGO", "RUST"))}; env.update(CARGO_HOME=W + "/cargo", SCCACHE_DIR=W + "/sccache", SCCACHE_SERVER_UDS=W + "/sc.sock", SCCACHE_CACHE_SIZE="20G", CARGO_NET_OFFLINE="true", PATH=f"{R}/tc/{t}/bin:" + os.environ["PATH"], RUSTC=f"{R}/tc/{t}/bin/rustc")
    def go(d, *a):
        u = resource.getrusage(resource.RUSAGE_CHILDREN); t0 = time.time(); q = subprocess.run([f"{R}/tc/{t}/bin/cargo", *a, *P["args"]], cwd=d, env=env, capture_output=True, text=True); dt = time.time() - t0
        assert q.returncode == 0, q.stderr[-2000:]; return dt
    try:
        A, B = W + "/un/projet", W + "/deux/projet"; r = []
        for d in (A, B): shutil.copytree(src, d, ignore=shutil.ignore_patterns("target", ".git"), symlinks=True)
        r.append(("dossier neuf, caches vides", go(A, "build"))); r.append(("autre dossier, caches pleins", go(B, "build")))
        L = []
        for i in range(4): modif(B, 100 + i); L.append(go(B, "build"))
        r.append(("après une modification", min(L[1:]))); r.append(("check, caches de build seuls", go(B, "check"))); L = []
        for i in range(4): modif(B, 200 + i); L.append(go(B, "check"))
        r.append(("check après une modification", min(L[1:]))); print(f"{c:14} " + "   ".join(f"{a} {b:.2f} s" for a, b in r), flush=True)
    finally:
        subprocess.run([os.path.expanduser("~/.local/bin/sccache"), "--stop-server"], env=env, capture_output=True); shutil.rmtree(W, ignore_errors=True)
