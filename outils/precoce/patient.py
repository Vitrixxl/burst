#!/usr/bin/env python3
"""patient.py <projet> <paires> <chaîne…> [--check] [--max cœurs] [--duree s] : mesure.py en alternance, mais seulement quand les autres laissent la machine ; un passage pendant lequel ils ont pris plus de --max cœurs ne compte pas."""
import sys, time; a = sys.argv[1:]; g = lambda n, d: float(a[a.index(n) + 1]) if n in a else d; MAX = g("--max", 3); DUREE = g("--duree", 1500); a = [x for i, x in enumerate(a) if x not in ("--max", "--duree") and (i == 0 or a[i - 1] not in ("--max", "--duree"))]
f = __file__.rsplit("/", 1)[0] + "/mesure.py"; sys.argv = [f] + a; s = open(f).read().split("res = {c: [] for c in cs}")[0]; exec(s.replace("__file__", repr(f)))
res = {c: [] for c in cs}; vus = {c: 0 for c in cs}; fin = time.time() + DUREE
def calme():
    while time.time() < fin:
        x = autres(); time.sleep(2); y = (autres() - x) / 2
        if y < MAX: return True
        time.sleep(3)
while time.time() < fin and min(len(l) for l in res.values()) < int(tours):
    c = min(cs, key=lambda c: (len(res[c]), vus[c])); 
    if not calme(): break
    r = un(c); vus[c] += 1; bon = r[4] <= MAX; print(f"  {c:44} {r[0]:6.2f} s CPU {r[1]:6.1f} {r[2]:6.1f} Gi RAM {r[3]:5d} autres {r[4]:.1f}{'' if bon else '  (écarté)'}", flush=True)
    if bon: res[c].append(r)
shutil.rmtree(f"{R}/target/mesure-{p}", ignore_errors=True)
for c, l in res.items():
    if l: m = sorted(x[0] for x in l); print(f"== {p} {quoi} {c:44} temps {m[0]:.2f} (médiane {m[len(m) // 2]:.2f})  CPU {min(x[1] for x in l):.1f}  {min(x[2] for x in l):.1f} Gi  RAM {sorted(x[3] for x in l)[len(l) // 2]} Mo, {len(l)} passages")
