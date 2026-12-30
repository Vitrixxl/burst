#!/usr/bin/env python3
"""objets.py a.rlib [b.rlib] : l'empreinte du contenu des objets d'un rlib, sans le suffixe que chaque session tire au hasard pour leurs noms ;
avec deux fichiers, les unités qui diffèrent."""
import hashlib, sys
def objets(f):
    b = open(f, "rb").read(); i = 8; longs = b""; h = {}
    while i < len(b):
        n, t = b[i:i+16].decode().strip(), int(b[i+48:i+58]); c = b[i+60:i+60+t]; i += 60 + t + t % 2
        if n == "//": longs = c; continue
        if n[0] == "/" and n[1:].isdigit(): n = longs[int(n[1:]):].split(b"/\n")[0].decode()
        if n.endswith(".o"): h.setdefault(n.split(".")[1], []).append(hashlib.md5(c).hexdigest())
    assert h, f; return h
a = objets(sys.argv[1])
if len(sys.argv) == 2: print(hashlib.md5(repr(sorted((k, sorted(v)) for k, v in a.items())).encode()).hexdigest()[:20])
else:
    b = objets(sys.argv[2]); d = [k for k in sorted({*a, *b}) if a.get(k) != b.get(k)]; print(f"{len(d)} unités diffèrent sur {len({*a, *b})}", d[:12])
