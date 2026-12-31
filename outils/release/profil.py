#!/usr/bin/env python3
"""profil.py <n> <commande…> : les fonctions qui exécutent le plus d'instructions (en millions)"""
import bisect, collections, os, re, subprocess, sys
D = os.path.dirname(os.path.abspath(__file__)); n = int(sys.argv[1]); per = int(os.environ.get("PER", "50000")); r = subprocess.run(["nice", "-n", "39", "taskset", "-c", "0-7", D + "/echantillon", str(per), *sys.argv[2:]], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True).stderr.split("\n")
ph = [l.split() for l in subprocess.run(["readelf", "-lW", sys.argv[2]], capture_output=True, text=True).stdout.splitlines() if l.strip().startswith("LOAD")]; seg = [(int(x[1], 16), int(x[2], 16), int(x[4], 16)) for x in ph]
s = sorted((int(l.split(" ", 2)[0], 16), l.split(" ", 2)[2]) for l in subprocess.run(["nm", "-C", sys.argv[2]], capture_output=True, text=True).stdout.splitlines() if l[0] != " "); A = [x[0] for x in s]; c = collections.Counter(); t = 0
for l in r:
    if not re.fullmatch(r"[0-9a-f]+", l): continue
    o = int(l, 16); t += 1; v = next((o - a + b for a, b, k in seg if a <= o < a + k), 0); i = bisect.bisect_right(A, v) - 1; c[re.sub(r"::h[0-9a-f]{16}$", "", s[i][1]) if o else "(ailleurs)"] += 1
print(f"{t * per / 1e6:.0f} M, perdus {r.count('PERDU')}"); [print(f"{k * per / 1e6:8.1f} {f[:170]}") for f, k in c.most_common(n)]
