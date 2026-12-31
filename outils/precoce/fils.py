#!/usr/bin/env python3
"""fils.py <chaîne> <projet> <n,n,…> [tours] : la dernière grosse crate seule, à froid (dépendances déjà faites), selon le nombre de fils du frontal"""
import json, os, re, resource, shutil, subprocess, sys, time, glob
D = os.path.dirname(os.path.abspath(__file__)); R = os.path.dirname(D); c, p, ns = sys.argv[1:4]; tours = int(sys.argv[4]) if len(sys.argv) > 4 else 2
P = json.load(open(R + "/projets.json"))[p]; T = f"{R}/target/fils-{c}"; tc = f"{R}/tc/{c}"; d = f"{R}/bench/{P['dir']}"
env = {**os.environ, "CARGO_NET_OFFLINE": "true", "CARGO_TARGET_DIR": T, "RUSTC": tc + "/bin/rustc", "RUSTFLAGS": "-Clinker-features=-lld", "CARGO_MAGASIN": "0", "CARGO_SEMIS": "0", "CARGO_BUILD_RUSTC_WRAPPER": ""}
if os.path.exists(tc + "/lib/libgit2.so.1.9"): env["LD_LIBRARY_PATH"] = tc + "/lib"
def rss():
    t = 0
    for q in os.listdir("/proc"):
        try:
            if q.isdigit() and tc in open(f"/proc/{q}/cmdline").read(): x = open(f"/proc/{q}/statm").read().split(); t += (int(x[1]) - int(x[2])) * 4096
        except OSError: pass
    return t >> 20
PIC = [0]
def b(e={}):
    q = subprocess.Popen([tc + "/bin/cargo", "build", "--lib"], cwd=d, env={**env, **e}, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True); PIC[0] = 0
    while q.poll() is None: PIC[0] = max(PIC[0], rss()); time.sleep(.02)
    assert q.returncode == 0, q.stderr.read()[-800:]
b(); nom = re.search(r'name = "([^"]+)"', open(d + "/Cargo.toml").read())[1].replace("-", "_"); res = {}
for t in range(tours):
    for n in ns.split(","):
        for f in glob.glob(f"{T}/debug/incremental/{nom}*"): shutil.rmtree(f)
        shutil.rmtree(f"{T}/debug/build/" + nom.replace("_", "-"), ignore_errors=True)
        a = resource.getrusage(resource.RUSAGE_CHILDREN); t0 = time.time(); b({"RUSTC_JOBS_FRONTEND": n} if n != "0" else {}); dt = time.time() - t0; z = resource.getrusage(resource.RUSAGE_CHILDREN)
        res.setdefault(n, []).append((round(dt, 2), round(z.ru_utime + z.ru_stime - a.ru_utime - a.ru_stime, 1), PIC[0]))
for n, l in res.items(): print(f"{n:>3} fils : {min(l)[0]:.2f} s, CPU {min(x[1] for x in l)}, RAM {min(x[2] for x in l)} Mo   {l}")
if "garde" not in sys.argv: shutil.rmtree(T, ignore_errors=True)
