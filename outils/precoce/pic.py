#!/usr/bin/env python3
"""pic.py <projet> <chaîne[:VAR=val]> … : au moment où la RAM propre est la plus haute d'un build à froid, quels processus la prennent, et combien de crates attendent (parties en avance)"""
import os, sys, re; a = sys.argv[1:]; f = os.path.dirname(os.path.abspath(__file__)) + "/mesure.py"; sys.argv = [f, a[0], "1", *a[1:]]; s = open(f).read().split("res = {c: [] for c in cs}")[0]
s = s.replace("__file__", repr(f)).replace("pic = max(pic, anon(q.pid)); time.sleep(.01)", "x = photo(q.pid); PH.append(x); pic = max(pic, sum(v[0] for v in x)); time.sleep(.02)"); PH = []
def photo(sid):
    r = []
    for q in os.listdir("/proc"):
        if not q.isdigit(): continue
        try:
            st = open(f"/proc/{q}/stat").read().rsplit(")", 1)[1].split()
            if int(st[3]) != sid: continue
            x = open(f"/proc/{q}/statm").read().split(); m = (int(x[1]) - int(x[2])) * 4096 >> 20; c = open(f"/proc/{q}/cmdline").read().split("\0"); n = c[c.index("--crate-name") + 1] if "--crate-name" in c else os.path.basename(c[0])
            r.append((m, n, int(st[11]) + int(st[12]), q))
        except (OSError, IndexError, ValueError): pass
    return r
exec(s)
for c in cs:
    PH.clear(); r = un(c); i = max(range(len(PH)), key=lambda i: sum(v[0] for v in PH[i])); P1 = PH[i]; apres = {v[3]: v[2] for v in PH[min(i + 5, len(PH) - 1)]}
    dort = [v for v in P1 if v[1] not in ("cargo", "compte") and apres.get(v[3], v[2] + 9) == v[2]]
    print(f"== {c} : pointe {r[3]} Mo à {i / len(PH) * 100:.0f} % du build ({r[0]:.1f} s) ; {len(P1)} processus ; immobiles : " + ", ".join(f"{v[1]} {v[0]}" for v in sorted(dort, reverse=True)) + "\n   " + ", ".join(f"{v[1]} {v[0]}" for v in sorted(P1, reverse=True)[:22]), flush=True)
shutil.rmtree(f"{R}/target/mesure-{p}", ignore_errors=True)
