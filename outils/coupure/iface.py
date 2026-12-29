#!/usr/bin/env python3
"""iface.py <rmeta> [<rmeta2>] : l'en-tête et les faits ; avec deux fichiers, ce qui diffère. iface.py -u <uses> : ce qui a été utilisé"""
import struct, sys
def lit(p):
    b = open(p, "rb").read(); assert b[:4] == b"rust", b[:8]
    strict, iface, facts, sid = b[24:40].hex(), b[40:56].hex(), *struct.unpack("<QQ", b[56:72])
    f = {}
    if facts: n = struct.unpack_from("<Q", b, facts)[0]; f = dict(struct.iter_unpack("<QQ", b[facts+8:facts+8+16*n])); assert len(f) == n
    return dict(v=b[7], taille=len(b), strict=strict, iface=iface, id=f"{sid:x}", faits=f)
def uses(p):
    b = open(p, "rb").read(); assert b[:13] == b"rustc uses v1"; i = 24; r = {}
    for _ in range(struct.unpack_from("<Q", b, 16)[0]):
        sid = struct.unpack_from("<Q", b, i)[0]; h = b[i+8:i+24].hex(); n = struct.unpack_from("<Q", b, i+24)[0]; i += 32
        r[f"{sid:x}"] = (h, dict(struct.iter_unpack("<QQ", b[i:i+16*n]))); i += 16*n
    return r
if __name__ == "__main__":
    if sys.argv[1] == "-u":
        for k, (h, f) in uses(sys.argv[2]).items(): print(k, h[:12], len(f), "faits", sum(v == 2**64-1 for v in f.values()), "inconnus")
        sys.exit()
    a = lit(sys.argv[1]); print({**a, "faits": len(a["faits"])})
    if len(sys.argv) > 2:
        b = lit(sys.argv[2]); x, y = a["faits"], b["faits"]
        print("strict", "=" if a["strict"] == b["strict"] else "≠", " interface", "=" if a["iface"] == b["iface"] else "≠", f" faits changés {sum(k in y and y[k] != v for k, v in x.items())} partis {len(x.keys() - y.keys())} nouveaux {len(y.keys() - x.keys())} sur {len(x)}")
