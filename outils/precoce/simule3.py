"""simule3.py <build.json> <check.json> : dates au plus tôt, cœurs illimités. Combine : L = les crates qui relient partent sur les .rmeta et n'attendent les objets qu'au moment de relier ;
Q = métadonnées précoces avec les corps utiles, queue (instances partagées) plus tard ; I = interface sans corps (κ), corps attendus à la vérification (prudent) ou à la génération."""
import sys; a = sys.argv[1:]; sys.argv = ["x", a[0], "20", "--precoce", a[1]]
sys.argv = ["x", a[0], "20", "--precoce", a[1]]
exec(open("simule.py").read().split("if __name__")[0])
RES = {}; LIEN = {}
for r in CK["rustc"] + D["rustc"]:
    f = [x[2] for x in r["ph"] if x[0] in ("resolve_crate", "late_resolve_crate")]
    if f: RES.setdefault((r["pkg"], r["v"], r["nom"]), max(f) / max(r["art"].get("metadata", r["d"]), .01))
    l = sum(x[1] for x in r["ph"] if x[0] == "link"); 
    if l: LIEN[(r["pkg"], r["v"], r["nom"])] = l / r["d"]
base = [list(u["d"]) for u in U]; ordre = topo(); trans = [set() for _ in U]
estlien = lambda u: u["kind"] in ("bin", "proc-macro", "custom-build", "cdylib", "dylib") and u["mode"] != "run-custom-build"
for i in ordre:
    for d in U[i]["deps"]:
        if d["index"] != i: trans[i] |= {d["index"]} | (trans[d["index"]] if not estlien(U[d["index"]]) or 1 else set())
libs = [{j for j in trans[i] if U[j].get("lib")} for i in range(n)]
def lance(L=False, Q=False, I=None, prudent=True):
    A = [0.0] * n; B = [0.0] * n; Z = [0.0] * n; F = [0.0] * n; pq = {}
    for i in ordre:
        u = U[i]; r = u.get("r"); b = base[i]; m = b[0] + b[1]; c = b[2]; li = estlien(u); run = u["mode"] == "run-custom-build"; key = (r["pkg"], r["v"], r["nom"]) if r else None
        if li: tot = m + c; part = min(.8, LIEN.get(key, .35)); fr, lk = tot * (1 - part), tot * part
        elif run or not u.get("lib"): fr, lk = m + c, 0
        s = 0.0
        for d in u["deps"]:
            j = d["index"]; v = U[j]
            x = F[j] if (run or not v.get("lib") or (li and not L)) else (A[j])
            if x > s: s = x; pq[i] = j
        if li and not L:
            for j in libs[i]: s = max(s, F[j])
        corps = max([B[j] for j in libs[i]], default=0) if not run else 0; queue = max([Z[j] for j in libs[i]], default=0) if not run else 0
        if li:
            t = s + fr * .5; t = max(t, corps, queue) + fr * .5; F[i] = max([t] + [F[j] for j in libs[i]]) + lk; A[i] = B[i] = Z[i] = F[i]
        elif not u.get("lib") or run: F[i] = s + fr; A[i] = B[i] = Z[i] = F[i]
        else:
            res = min(1, RES.get(key, .3)) * b[0]
            if I is not None: A[i] = s + res + I * (b[0] - res if b[0] > res else 0); x = max(A[i], corps) if prudent else A[i]; B[i] = x + max(0, b[0] - (A[i] - s)); Z[i] = max(B[i], corps, queue) + b[1]
            elif Q: A[i] = B[i] = s + b[0]; Z[i] = max(A[i], queue) + b[1]
            else: A[i] = B[i] = Z[i] = s + m
            F[i] = max(Z[i], queue) + c
    i = max(range(n), key=lambda i: F[i]); g = max(range(n), key=lambda i: sum(base[i])); return F[i], F[g] - sum(base[g]), U[g]["nom"]
print(D["projet"], "borne des cœurs %.1f s" % (sum(r["cpu"] for r in D["rustc"]) / 20))
for nom, kw in [("actuel", {}), ("L", dict(L=1)), ("Q", dict(Q=1)), ("L+Q", dict(L=1, Q=1)), ("L+I .2 prudent", dict(L=1, I=.2)), ("L+I .2 au mieux", dict(L=1, I=.2, prudent=False)), ("L+I .4 prudent", dict(L=1, I=.4)), ("L+I .4 au mieux", dict(L=1, I=.4, prudent=False))]:
    t, d, g = lance(**kw); print(f"  {nom:18} {t:5.1f} s   ({g} part à {d:.1f} s)")

import itertools
def frontal(f):  # le frontal de la plus grosse crate f fois plus court
    g = max(range(n), key=lambda i: sum(base[i])); s = base[g]; base[g] = [x * f for x in s]; r = lance(L=1, I=.3)[0]; base[g] = s; return r
print("  L+I .3, la plus grosse crate /1,5 :  %.1f s" % frontal(1 / 1.5))
