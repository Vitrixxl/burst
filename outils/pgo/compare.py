#!/usr/bin/env python3
"""compare.py <tours> <config,config…> <projet:scénario…>  [-- réglages de bench.py] : builds alternés, puis temps, CPU et RAM contre la première config.
Une config est dans configs.json ; « <chaîne> », « <chaîne>-llvm » et « <chaîne>-j1 » sont ajoutées au besoin."""
import json, os, subprocess, sys
R = os.path.expanduser("~/.cache/rustc-rapide"); n, cfgs, cas = int(sys.argv[1]), sys.argv[2].split(","), sys.argv[3:]
opt = []
if "--" in cas: i = cas.index("--"); cas, opt = cas[:i], cas[i + 1:]
c = json.load(open(R + "/configs.json"))
for k in cfgs:
    if k in c: continue
    t = k.removesuffix("-llvm").removesuffix("-j1"); e = {"RUSTC": f"$R/tc/{t}/bin/rustc", "RUSTFLAGS": "-Clinker-features=-lld"}
    if k.endswith("-llvm"): e["RUSTC_DEV_BACKEND"] = "llvm"
    if k.endswith("-j1"): e["RUSTC_JOBS_FRONTEND"] = "1"
    c[k] = {"env": e, "cargo": f"$R/tc/{t}/bin/cargo"}
json.dump(c, open(R + "/configs.json", "w"), indent=1); J = R + "/resultats.jsonl"; res = {}
for r in range(n):
    for x in cas:
        p, s = x.split(":")
        for k in (cfgs if r % 2 == 0 else cfgs[::-1]):
            a = os.path.getsize(J) if os.path.exists(J) else 0
            q = subprocess.run([sys.executable, R + "/bench.py", k, "-p", p, "-s", s, *opt], capture_output=True, text=True); print(q.stdout.strip() or q.stderr[-600:], flush=True)
            if q.returncode: continue
            f = open(J); f.seek(a); res.setdefault((x, k), []).extend(json.loads(l) for l in f)
print(f"\n| cas | config | temps (min, écart) | CPU | RAM de pointe | propres |\n|---|---|---|---|---|---|")
for x in cas:
    ref = None
    for k in cfgs:
        L = res.get((x, k)); 
        if not L: print(f"| {x} | {k} | échec | | | |"); continue
        ok = [l for l in L if not l.get("pollue")] or L; m = min(l["mur"] for l in ok); M = max(l["mur"] for l in ok); u = min(l["cpu"] for l in ok); a = min(l["ram"] for l in ok); ref = ref or (m, u, a)
        d = lambda v, i: "" if k == cfgs[0] else f" ({100*(v/ref[i]-1):+.0f} %)"
        print(f"| {x} | {k} | {m:.2f} s{d(m,0)} … {M:.2f} | {u:.1f} s{d(u,1)} | {a} Mo{d(a,2)} | {sum(not l.get('pollue') for l in L)}/{len(L)} |")
