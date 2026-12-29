#!/usr/bin/env python3
"""inc.py <config> <projet> [dev|check] : ce que coûte chaque unité quand on change une ligne (cible gardée d'une fois sur l'autre)."""
import glob, json, os, re, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
src = open(os.path.dirname(os.path.abspath(__file__)) + "/bench.py").read().rsplit("main()", 1)[0]; exec(src)
cfgn, p, mode = sys.argv[1], sys.argv[2], (sys.argv[3:] or ["dev"])[0]
c = json.load(open(R + "/configs.json"))[cfgn]; sub = lambda s: s.replace("$R", R); P = PROJ[p]; d = f"{B}/{P['dir']}"; f = f"{d}/{P['edit']}"
t = f"{R}/target/inc-{cfgn}/{p}"; env = {**os.environ, "CARGO_BUILD_RUSTC_WRAPPER": "", "CARGO_NET_OFFLINE": "true", "CARGO_TARGET_DIR": t, **{k: sub(v) for k, v in c.get("env", {}).items()}}
cmd = [sub(c.get("cargo", "cargo")), {"dev": "build", "check": "check"}[mode], *map(sub, c.get("args", []))]
def go(*x):
    a = time.monotonic(); r = subprocess.run(cmd + list(x), cwd=d, env=env, stderr=subprocess.PIPE, text=True)
    if r.returncode: sys.exit(r.stderr[-2500:])
    return time.monotonic() - a
edit(f, 1); print(f"amorçage {go():.1f} s"); edit(f, 2); go(); print(f"à vide {go():.2f} s")
edit(f, 3); w = go("--timings"); edit(f, None)
h = open(sorted(glob.glob(t + "/cargo-timings/cargo-timing-2*.html"))[-1]).read()
U = json.loads(re.search(r"const UNIT_DATA = (\[.*?\]);\n", h, re.S).group(1))
print(f"{cfgn} {p} {mode} : {w:.2f} s")
for u in sorted(U, key=lambda u: u["start"]):
    if u["duration"] > 0.03: print(f"  {u['start']:5.2f} → {u['start']+u['duration']:5.2f}  {u['duration']:5.2f} s (rmeta {u.get('rmeta_time') or 0:4.2f})  {u['name']} {u['target'].strip()}")
