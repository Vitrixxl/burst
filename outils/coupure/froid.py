#!/usr/bin/env python3
"""froid.py <config> <projet> [n] : un build à froid ; octets écrits, taille de la cible, et les n derniers processus (début, fin, CPU, octets écrits)"""
import json, os, re, shutil, subprocess, sys, time
R = os.path.expanduser("~/.cache/rustc-rapide"); c, p, n = (sys.argv[1:] + ["14"])[:3]; P = json.load(open(R + "/projets.json"))[p]; T = f"{R}/target/froid-{c}"; J = f"{R}/logs/froid.tsv"; W = f"{R}/logs/froid-w.py"; shutil.rmtree(T, ignore_errors=True)
open(W, "w").write(f'''#!/usr/bin/python3 -IS
import os, sys, time
a = sys.argv[1:]; t = time.time(); pid = os.fork()
if pid == 0: os.execvp(a[0], a)
_, st, u = os.wait4(pid, 0); n = a[a.index("--crate-name") + 1] if "--crate-name" in a else os.path.basename(a[0]) + (" " + a[a.index("-o") + 1].rsplit("/", 1)[-1] if "-o" in a else "")
open({J!r}, "a").write(f"{{t}}\\t{{time.time() - t}}\\t{{u.ru_utime}}\\t{{u.ru_stime}}\\t{{u.ru_oublock // 2048}}\\t{{n}}\\n"); sys.exit(os.waitstatus_to_exitcode(st) & 255)
'''); os.chmod(W, 0o755); L = f"{R}/logs/froid-cc.sh"; open(L, "w").write(f"#!/bin/sh\nexec {W} cc -fuse-ld=mold \"$@\"\n"); os.chmod(L, 0o755); open(J, "w").close()
cfg = json.load(open(R + "/configs.json"))[c]; env = {**os.environ, "CARGO_NET_OFFLINE": "true", "CARGO_TARGET_DIR": T, **{k: v.replace("$R", R) for k, v in cfg["env"].items()}, "CARGO_BUILD_RUSTC_WRAPPER": W}
env["RUSTFLAGS"] = env.get("RUSTFLAGS", "") + " -Clinker=" + L
t = time.time(); r = subprocess.run([cfg["cargo"].replace("$R", R), "build", *cfg.get("args", [])], cwd=f"{R}/bench/{P['dir']}", env=env, capture_output=True, text=True); fin = time.time() - t; assert r.returncode == 0, r.stderr[-900:]
X = sorted((float(a) - t, float(b), float(k), float(s), int(o), m) for a, b, k, s, o, m in (l.rstrip("\n").split("\t") for l in open(J))); du = subprocess.run(["du", "-sm", T], capture_output=True, text=True).stdout.split()[0]
print(f"{c} {p} : {fin:.1f} s ; cible {du} Mo ; {sum(x[4] for x in X)} Mo écrits ; système {sum(x[3] for x in X):.0f} s, utilisateur {sum(x[2] for x in X):.0f} s ; éditions de liens {sum(x[1] for x in X if x[5].startswith('cc ')):.0f} s d'attente pour {sum(x[2] + x[3] for x in X if x[5].startswith('cc ')):.0f} s de CPU")
for a, b, k, s, o, m in sorted(X, key=lambda x: -(x[0] + x[1]))[:int(n)]: print(f"  {a:6.1f} -> {a + b:6.1f} ({b:5.1f} s, CPU {k:4.1f} + {s:4.1f})  {m}")
G = subprocess.run(f"cd {T} && find . -type f -printf '%s %f\\n' | sed -E 's/[^ ]*\\.(rlib|rmeta|o|so|d|bin|a)$/.\\1/; s/ [^.].*/ autre/' | awk '{{a[$2]+=$1}} END {{for (k in a) if (a[k] > 2e7) printf \"%d Mo %s, \", a[k]/1048576, k}}'", shell=True, capture_output=True, text=True).stdout; print("  par type :", G)
shutil.rmtree(T, ignore_errors=True)
