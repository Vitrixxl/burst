#!/usr/bin/env python3
"""somme.py : lit un journal de suite.py (entrée standard) et additionne chaque partie, sans la compilation à froid ni la première étape"""
import re, sys
n, r = None, {}
for l in sys.stdin:
    if l.startswith("== "): n = l[3:].strip(); r[n] = []
    m = re.match(r"(\S+)\s+([\d.]+) G  mur\s+([\d.]+) s  cpu\s+([\d.]+) s  1er passage repris (\d+)/(\d+), 2nd (\d+)/(\d+)", l)
    if m: r.setdefault(n, []).append([m[1]] + [float(x) for x in m.groups()[1:]])
for n, l in r.items():
    print(f"{n}: froid {l[0][1]:.0f} G {l[0][2]:.1f} s ; {len(l) - 2} étapes : " + " ".join(f"{sum(x[i] for x in l[2:]):.{d}f} {u}" for i, d, u in ((1, 0, "G"), (2, 1, "s"), (3, 0, "s de CPU"))) + f", repris {sum(x[4] for x in l[2:]):.0f}/{sum(x[5] for x in l[2:]):.0f} puis {sum(x[6] for x in l[2:]):.0f}/{sum(x[7] for x in l[2:]):.0f}")
