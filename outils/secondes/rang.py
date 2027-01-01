"""rang.py <chaîne A> <chaîne B> <projets…> : commit par commit, instructions et morceaux refaits"""
import json, sys, os
a, b, *P = sys.argv[1:]
for p in P:
    if not all(os.path.exists(f"res/k{c}-{p}.jsonl") for c in (a, b)): continue
    X, Y = ([json.loads(l) for l in open(f"res/k{c}-{p}.jsonl")] for c in (a, b)); S = [0, 0, 0, 0]; print("==", p)
    for x, y in zip(X, Y):
        f = lambda z: z["cache"].get("part made", 0) + 0; t = lambda z: z["cache"].get("part made", 0) + z["cache"].get("part found", 0); u = lambda z: z["cache"].get("after import made", 0)
        if x["etape"] != "-": S = [s + v for s, v in zip(S, (x["g"], y["g"], f(x), f(y)))]
        print(f"  {x['etape']:10} {x['g']:8.1f} → {y['g']:8.1f} G ({100 * (y['g'] / x['g'] - 1):+5.1f} %)   morceaux refaits {f(x):4d}/{t(x):4d} → {f(y):4d}/{t(y):4d}   unités refaites après l'import {u(x):4d} → {u(y):4d}")
    print(f"  après modification : {S[0]:.0f} → {S[1]:.0f} G ({100 * (S[1] / S[0] - 1):+.1f} %), morceaux {S[2]} → {S[3]}")
