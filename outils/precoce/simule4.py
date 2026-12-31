"""simule4.py <build.json> <check.json> [cœurs] : ordonnanceur complet. Chaque unité est une suite de morceaux (durée, cœurs, ce qu'ils attendent) ; une unité en pause rend sa place."""
import sys; a = sys.argv[1:]; N = int(a[2]) if len(a) > 2 else 20
src = open("simule3.py").read().split("def lance(")[0]; sys.argv = ["x", a[0], a[1]]; exec(src)
def morceaux(L, I, crit=None):
    S = []
    for i, u in enumerate(U):
        r = u.get("r"); b = base[i]; m = b[0] + b[1]; c = b[2]; li = estlien(u); run = u["mode"] == "run-custom-build"; key = (r["pkg"], r["v"], r["nom"]) if r else None; p = u["c"]
        d0 = []; ok = crit is None or i in crit
        for d in u["deps"]:
            j = d["index"]; v = U[j]
            if run or not v.get("lib") or (li and not (L and ok)): d0.append((j, "F"))
            else: d0.append((j, "A" if (I and ok) else "B"))
        if li and not (L and ok): d0 += [(j, "F") for j in libs[i]]
        if li:
            tot = m + c; part = min(.8, LIEN.get(key, .35)); fr, lk = tot * (1 - part), tot * part
            S.append([(fr * .35, p[0], d0, "A"), (fr * .65, p[0], [(j, "B") for j in libs[i]] if I and ok else [], "B"), (lk, 1, [(j, "F") for j in libs[i]], "F")])
        elif run or not u.get("lib"): S.append([(m + c, max(.2, u["c"][0]), d0, "F")])
        else:
            res = min(1, RES.get(key, .3)) * b[0]; x = min(m, res + I * max(0, b[0] - res)) if I else m
            S.append([(x, p[0], d0, "A"), (m - x, p[0], [(j, "B") for j in libs[i]] if I and ok else [], "B"), (c, p[2], [], "F")])
    return S
def ordonnance(S, N):
    att = [[len(set(q)) for _, _, q, _ in s] for s in S]; suiv = {}
    for i, s in enumerate(S):
        for k, (_, _, q, _) in enumerate(s):
            for e in set(q): suiv.setdefault(e, []).append((i, k))
    ch = {}
    def lon(i, k):
        if (i, k) in ch: return ch[i, k]
        ch[i, k] = 0; s = S[i]; nom = s[k][3]; x = lon(i, k + 1) if k + 1 < len(s) else 0
        ev = [(i, nom)] + ([(i, y) for y in "ABF" if y < nom or 1] if k == len(s) - 1 and len(s) == 1 else [])
        for e in ev:
            for t in suiv.get(e, []): x = max(x, lon(*t))
        ch[i, k] = s[k][0] + x; return ch[i, k]
    sys.setrecursionlimit(20000)
    for i, s in enumerate(S):
        for k in range(len(s)): lon(i, k)
    pos = [0] * len(S); actif = {}; t = occ = 0.0; pause = 0; pmax = 0
    pret = {(i, 0) for i in range(len(S)) if att[i][0] == 0}; dem = set()
    while pret or actif:
        for i, k in sorted(pret, key=lambda x: -ch[x]):
            if len(actif) >= N: break
            pret.discard((i, k)); actif[i] = [k, S[i][k][0]]; dem.add(i)
        fini = [i for i in actif if actif[i][1] <= 1e-9]
        if fini:
            for i in fini:
                k = actif[i][0]; noms = [S[i][k][3]] if len(S[i]) > 1 else ["A", "B", "F"]
                for nom in noms:
                    for (j, l) in suiv.get((i, nom), []):
                        att[j][l] -= 1
                        if att[j][l] == 0 and pos[j] == l and j not in actif: pret.add((j, l))
                pos[i] = k + 1
                if k + 1 < len(S[i]):
                    if att[i][k + 1] == 0: actif[i] = [k + 1, S[i][k + 1][0]]
                    else: del actif[i]
                else: del actif[i]; dem.discard(i)
            pmax = max(pmax, len(dem) - len(actif)); continue
        if not actif: raise SystemExit("bloqué")
        c = sum(S[i][k][1] for i, (k, _) in actif.items()); v = min(1, N / c); dt = min(x for _, x in actif.values()) / v; t += dt; occ += dt * v * c
        for i in actif: actif[i][1] -= dt * v
    return t, occ / t, pmax
def longue(S):
    pass
print(D["projet"], N, "cœurs")
for nom, kw in [("actuel", dict(L=0, I=0)), ("L", dict(L=1, I=0)), ("L + interface κ=.15", dict(L=1, I=.15)), ("L + interface κ=.3", dict(L=1, I=.3)), ("L + interface κ=.5", dict(L=1, I=.5))]:
    t, o, p = ordonnance(morceaux(**kw), N); print(f"  {nom:24} {t:5.1f} s  {o:4.1f} cœurs  {p:3d} en pause au plus")
