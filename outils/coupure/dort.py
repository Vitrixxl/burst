#!/usr/bin/env python3
"""dort.py <motif de crate> <commande...> : lance la commande (le noyau ne montre les appels système qu'à un ancêtre) ; où dorment les fils des rustc qui compilent ces crates ? (état, fonction du noyau, nom du fil), toutes les 20 ms"""
import collections, os, re, subprocess, sys, time
m = re.compile(sys.argv[1]); P = subprocess.Popen(sys.argv[2:]); C = collections.Counter(); n = collections.Counter()
while P.poll() is None:
    for p in os.listdir("/proc"):
        if not p.isdigit(): continue
        try:
            c = open(f"/proc/{p}/cmdline").read().split("\0")
            if "--crate-name" not in c or not m.search(c[c.index("--crate-name") + 1]) or not c[0].endswith("rustc"): continue
            k = c[c.index("--crate-name") + 1]; n[k] += 1; T = []
            for t in os.listdir(f"/proc/{p}/task"):
                s = open(f"/proc/{p}/task/{t}/stat").read(); e = s.rsplit(")", 1)[1].split()[0]; nom = s.split("(", 1)[1].rsplit(")", 1)[0]; w = open(f"/proc/{p}/task/{t}/wchan").read(); q = ""
                if e == "D":
                    a = open(f"/proc/{p}/task/{t}/syscall").read().split(); q = f"appel {a[0]}"
                    if a[0] in ("0", "1", "74", "75", "77", "17", "18"):
                        try: q += " " + os.path.basename(os.readlink(f"/proc/{p}/fd/{int(a[1], 16)}"))[-26:]
                        except OSError: pass
                    elif a[0] in ("-1", "running"): q += " défaut de page"
                T.append((nom[:12], e, w[:22], q))
            for x in set(T): C[(k, *x)] += 1
        except (OSError, IndexError, ValueError): pass
    time.sleep(0.02)
for (k, nom, e, w, q), v in C.most_common(28): print(f"{100 * v / n[k]:5.0f} % {k:24} {nom:13} {e} {w} {q}")
