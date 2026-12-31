#!/usr/bin/env python3
"""frise.py <trace.json> : la chaîne qui a fait attendre la fin, en suivant à rebours ce que chaque unité attendait (début, .rmeta, fin, fils, CPU), et les cœurs occupés par seconde"""
import json, sys; sys.argv = ["x", sys.argv[1], "20"]; exec(open(__file__.rsplit("/", 1)[0] + "/simule.py").read().split("if __name__")[0])
deb = {i: u["t"]["start"] for i, u in enumerate(U) if u.get("t")}; fin = {i: deb[i] + sum(U[i]["d"]) for i in deb}; met = {i: deb[i] + U[i]["d"][0] + U[i]["d"][1] for i in deb}
i = max(fin, key=fin.get); vu = 0; L = []
while i is not None:
    u = U[i]; r = u.get("r") or {}; L.append(f"  {deb[i]:6.2f} → .rmeta {met[i]:6.2f} → fin {fin[i]:6.2f}   {u['nom']:32} CPU {u['cpu']:5.1f}  fils {r.get('fils') or 1}" + "".join(f"  {k} {v:.2f}" for k, v in (r.get("art") or {}).items() if k != "metadata" and k != "link") + ("  attente " + " ".join(f"{x[1]:.2f}" for x in r["ph"] if x[0].startswith("wait_for")) if r.get("ph") else ""))
    lie = not u.get("lib") or u["mode"] == "run-custom-build"; c = [(fin[d["index"]] if lie or not U[d["index"]].get("lib") else met[d["index"]], d["index"]) for d in u["deps"] if d["index"] in deb]; i = max(c)[1] if c else None
print(f"{D['projet']} {D['chaine']} : {D['fin']:.1f} s, CPU {sum(r['cpu'] for r in D['rustc']):.0f} s"); print("\n".join(reversed(L)))
occ = [0] * (int(max(fin.values())) + 2)
for i in deb:
    d = fin[i] - deb[i] or .001
    for s in range(int(deb[i]), int(fin[i]) + 1): occ[s] += U[i]["cpu"] * max(0, min(fin[i], s + 1) - max(deb[i], s)) / d
print("  cœurs :", " ".join(f"{x:.0f}" for x in occ))
