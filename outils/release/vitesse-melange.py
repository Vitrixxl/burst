#!/usr/bin/env python3
"""vitesse-melange.py <dossier> <a> <b> : le programme melange, compilé de deux façons (<dossier>/{a,b}/<nombre d'unités>) : instructions de b par rapport à a, un travail par crate connue"""
import math, os, re, subprocess, sys
D, a, b = sys.argv[1:]; C = next(d for d in (os.path.expanduser("~/.cache/rustc-partage/outils/compte"), os.path.expanduser("~/.cache/rustc-rapide/partage/compte")) if os.path.exists(d))
def go(p, w): r = subprocess.run(["nice", "-n", "19", C, p, w], capture_output=True, text=True); return float(re.search(r"COMPTE ([\d.]+)", r.stderr)[1]), r.stdout
V = sorted(v for v in os.listdir(f"{D}/{a}") if os.path.exists(f"{D}/{b}/{v}")); W = subprocess.run([f"{D}/{a}/{V[0]}", "?"], capture_output=True, text=True).stdout.split(); T = []; A = []; B = []; g = lambda l: 100 * math.exp(sum(map(math.log, l)) / len(l)) - 100
for w in W:
    x, y = [go(f"{D}/{a}/{v}", w) for v in V], [go(f"{D}/{b}/{v}", w) for v in V]; assert len({r[1] for r in x + y}) == 1, w
    l = [q[0] / p[0] for p, q in zip(x, y)]; T += [l]; e = lambda z: 100 * (max(r[0] for r in z) / min(r[0] for r in z) - 1); print(f"{w:9} {g(l):+6.2f} %   ({', '.join(f'{100 * q - 100:+.2f}' for q in l)})   écart entre nombres d'unités : {a} {e(x):.1f} %, {b} {e(y):.1f} %   {x[0][0]:.2f} G", flush=True)
print(f"en tout {g([q for l in T for q in l]):+.2f} %, par nombre d'unités ({', '.join(V)}) : {', '.join(f'{g([l[i] for l in T]):+.2f}' for i in range(len(V)))} ; {sum(g(l) < -.1 for l in T)} travaux plus rapides, {sum(g(l) > .1 for l in T)} plus lents")
