#!/usr/bin/env python3
"""cycle.py <config> <projet> [build|check] : après une modification, chaque processus : début, durée, CPU, instructions n'y sont pas ; qui fait attendre ?"""
import json, os, re, shutil, subprocess, sys, time
R = os.path.expanduser("~/.cache/rustc-rapide"); __file__ = R + "/bench.py"; exec(open(R + "/bench.py").read().rsplit("main()", 1)[0])
c, p, quoi = (sys.argv[1:] + ["build"])[:3]; P = PROJ[p]; d = f"{B}/{P['dir']}"; f = f"{d}/{P['edit']}"; T = f"{R}/target/cycle-{c}"; J = f"{R}/logs/cycle.tsv"; W = f"{R}/logs/cycle-w.py"
open(W, "w").write(f'''#!/usr/bin/python3 -IS
import os, sys, time
a = sys.argv[1:]; t = time.time(); pid = os.fork()
if pid == 0: os.execvp(a[0], a)
_, st, u = os.wait4(pid, 0); n = a[a.index("--crate-name") + 1] if "--crate-name" in a else os.path.basename(a[0]) + (" " + a[a.index("-o") + 1].rsplit("/", 1)[-1] if "-o" in a else "")
open({J!r}, "a").write(f"{{t}}\\t{{time.time() - t}}\\t{{u.ru_utime + u.ru_stime}}\\t{{n}}\\n"); sys.exit(os.waitstatus_to_exitcode(st) & 255)
'''); os.chmod(W, 0o755); L = f"{R}/logs/cycle-cc.sh"; open(L, "w").write(f"#!/bin/sh\nexec {W} cc -fuse-ld=mold \"$@\"\n"); os.chmod(L, 0o755)
cfg = json.load(open(R + "/configs.json"))[c]; env = {**os.environ, "CARGO_NET_OFFLINE": "true", "CARGO_TARGET_DIR": T, **{k: v.replace("$R", R) for k, v in cfg["env"].items()}, "CARGO_BUILD_RUSTC_WRAPPER": W}
env["RUSTFLAGS"] = env.get("RUSTFLAGS", "") + " -Clinker=" + L; cargo = cfg["cargo"].replace("$R", R); go = lambda: subprocess.run([cargo, quoi], cwd=d, env=env, capture_output=True, text=True)
try:
    edit(f, 1); r = go(); assert r.returncode == 0, r.stderr[-900:]
    for i in range(3): edit(f, 10 + i); go() if i < 2 else None
    open(J, "w").close(); t = time.time(); go(); fin = time.time() - t
finally: edit(f, None)
X = sorted((float(a) - t, float(b), float(k), n) for a, b, k, n in (l.rstrip("\n").split("\t") for l in open(J)))
print(f"{c} {p} {quoi} : {fin:.2f} s en tout ; premier rustc à {X[0][0]:.2f} s ; fin du dernier à {max(a + b for a, b, _, _ in X):.2f} s")
for a, b, k, n in X: print(f"  {a:6.2f} -> {a + b:6.2f}  ({b:5.2f} s, CPU {k:5.2f})  {n}")
shutil.rmtree(T, ignore_errors=True)
