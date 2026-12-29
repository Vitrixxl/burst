#!/usr/bin/env python3
"""critique.py <config> <projet> [args cargo] : un build à froid avec --timings, puis son chemin critique."""
import glob, json, os, re, shutil, subprocess, sys
sys.argv, extra = sys.argv[:3], sys.argv[3:]
R = os.path.dirname(os.path.abspath(__file__)); cfgn, p = sys.argv[1:3]
D = json.load(open(R + "/projets.json"))[p]["dir"]
c = json.load(open(R + "/configs.json"))[cfgn]; sub = lambda s: s.replace("$R", R)
t = f"{R}/target/crit-{cfgn}/{p}"; shutil.rmtree(t, ignore_errors=True)
env = {**os.environ, "CARGO_BUILD_RUSTC_WRAPPER": "", "CARGO_NET_OFFLINE": "true", "CARGO_TARGET_DIR": t, **{k: sub(v) for k, v in c.get("env", {}).items()}}
r = subprocess.run([sub(c.get("cargo", "cargo")), *(extra or ["build"]), "--timings", *map(sub, c.get("args", []))], cwd=f"{R}/bench/{D}", env=env, stderr=subprocess.PIPE, text=True)
if r.returncode: sys.exit(r.stderr[-2000:])
h = open(sorted(glob.glob(t + "/cargo-timings/cargo-timing-2*.html"))[-1]).read()
U = json.loads(re.search(r"const UNIT_DATA = (\[.*?\]);\n", h, re.S).group(1)); by = {u["i"]: u for u in U}
end = lambda u: u["start"] + u["duration"]
def rmeta(u):
    if u.get("rmeta_time"): return u["start"] + u["rmeta_time"]
    for s in u.get("sections") or []:
        if s[0] == "codegen": return u["start"] + s[1]["start"]
    return end(u)
print(f"{cfgn} {p} : fin {max(map(end, U)):.1f} s, {len(U)} unités, somme {sum(u['duration'] for u in U):.0f} s")
par = {}
for u in U:
    for k in ("unblocked_units", "unlocked_units"):
        for v in u.get(k) or []: par[v] = (u["i"], "fin")
    for k in ("unblocked_rmeta_units", "unlocked_rmeta_units"):
        for v in u.get(k) or []: par[v] = (u["i"], "rmeta")
u = max(U, key=end); ch = [(u, "fin")]
while u["i"] in par: i, how = par[u["i"]]; u = by[i]; ch.append((u, how))
print("chemin critique :")
for u, how in reversed(ch):
    e = rmeta(u) if how == "rmeta" else end(u)
    print(f"  {u['start']:6.2f} → {e:6.2f}  {e-u['start']:5.2f} s  {u['name']} {u['target'].strip()} ({how})")
print("plus longues unités :")
for u in sorted(U, key=lambda u: -u["duration"])[:14]:
    print(f"  {u['duration']:6.2f} s  (rmeta {rmeta(u)-u['start']:5.2f})  {u['name']} {u['target'].strip()}")
