#!/usr/bin/env python3
"""quicpu.py <config> <projet> : qui consomme le CPU d'un build à froid, rustc par crate et le reste (C, scripts, éditeur de liens)."""
import json, os, re, shutil, subprocess, sys, collections
R = os.path.dirname(os.path.abspath(__file__)); cfgn, p = sys.argv[1:3]
D = json.load(open(R + "/projets.json"))[p]["dir"]
c = json.load(open(R + "/configs.json"))[cfgn]; sub = lambda s: s.replace("$R", R); t = f"{R}/target/quicpu"; j = f"{R}/logs/quicpu.tsv"
shutil.rmtree(t, ignore_errors=True); open(j, "w").close()
w = R + "/logs/quicpu-w.py"
open(w, "w").write(f'''#!/usr/bin/python3 -IS
import os, sys
a = sys.argv[1:]; pid = os.fork()
if pid == 0: os.execvp(a[0], a)
_, st, u = os.wait4(pid, 0); n = a[a.index("--crate-name") + 1] if "--crate-name" in a else "?"
k = "prod" if "--test" not in a else "test"
with open({j!r}, "a") as f: f.write(f"{{n}}\\t{{u.ru_utime + u.ru_stime:.3f}}\\t{{u.ru_maxrss // 1024}}\\t{{k}}\\n")
sys.exit(os.waitstatus_to_exitcode(st) & 255)
'''); os.chmod(w, 0o755)
env = {**os.environ, "CARGO_NET_OFFLINE": "true", "CARGO_TARGET_DIR": t, **{k: sub(v) for k, v in c.get("env", {}).items()}, "CARGO_BUILD_RUSTC_WRAPPER": w}
import resource
r = subprocess.run([sub(c.get("cargo", "cargo")), "build"], cwd=f"{R}/bench/{D}", env=env, stderr=subprocess.PIPE, text=True)
if r.returncode: sys.exit(r.stderr[-1500:])
u = resource.getrusage(resource.RUSAGE_CHILDREN); tot = u.ru_utime + u.ru_stime
L = [l.rstrip("\n").split("\t") for l in open(j)]; C = collections.Counter(); M = {}
for n, s, m, _ in L: C[n] += float(s); M[n] = max(M.get(n, 0), int(m))
print(f"{cfgn} {p} : CPU total {tot:.0f} s, rustc (et ses éditions de liens) {sum(C.values()):.0f} s, le reste (C, scripts, cargo) {tot - sum(C.values()):.0f} s")
for n, s in C.most_common(22): print(f"  {s:6.1f} s  {M[n]:5d} Mo  {n}")
shutil.rmtree(t, ignore_errors=True)
