#!/usr/bin/env python3
"""decoupe.py <dossier de dumps/<étape>/<crate>…> : simule des règles de regroupement en 16 unités sur le vrai placement de vraies versions qui se suivent.
Pour chaque règle : part du poids à refaire d'une version à l'autre (unités dont la composition ou le nom change), le minimum possible (modules touchés), la plus grosse unité et les copies en trop."""
import collections, glob, math, os, sys
D = sys.argv[1]; ET = sorted(os.listdir(D), key=lambda x: int(x.split("-")[0])); MAX = 16; MIN = 1800
def lit(f):
    u = {}; n = None
    for l in open(f):
        if l[0] == "U": n = l[2:].strip(); u[n] = {}
        else: h, s, i = l.rsplit(None, 2); u[n][h] = (int(s), i == "1")
    return u
taille = lambda it: sum(s for s, _ in it.values())
def commun(a, b, q=lambda x: x):
    if len(a) > len(b): a, b = b, a
    return q(sum(s for h, (s, i) in a.items() if i and h in b))
def fusionne(U, cle, q, renumerote):
    """la règle de rustc, avec des tailles arrondies par `cle` et des recouvrements par `q`"""
    L = [[n, dict(it), cle(taille(it))] for n, it in sorted(U.items())]
    def fond(dst, src): dst[1].update({h: v for h, v in src[1].items()}); dst[2] = (dst[2] + src[2]) if cle is not exact else taille(dst[1])
    while len(L) > MAX:
        L.sort(key=lambda x: -x[2]); d = L[MAX - 1]; mo, mi = 0, MAX
        for i in range(MAX, len(L)):
            if L[i][2] <= mo: break
            o = commun(d[1], L[i][1], q)
            if o > mo: mo, mi = o, i
        s = L[mi]; L[mi] = L[-1]; L.pop(); fond(d, s)
    while len(L) > 1 and any(x[2] < MIN for x in L): L.sort(key=lambda x: -x[2]); s = L.pop(); fond(L[-1], s)
    if renumerote: L.sort(key=lambda x: -x[2]); return {f"cgu.{i}": x[1] for i, x in enumerate(L)}
    return {x[0]: x[1] for x in L}
exact = lambda x: x
def arrondi(b): return lambda x: 0 if x <= 0 else round(b ** round(math.log(x, b)))
def par_nom(U, seuil=None):
    """unités dans l'ordre des noms, coupées d'après les noms : un nœud de l'arbre des modules reste entier tant qu'il est petit"""
    tot = sum(map(taille, U.values())); cible = max(tot / MAX, MIN); L = sorted(U.items()); r = []
    for n, it in L:
        if r and taille(r[-1][1]) + taille(it) < cible * 1.2: r[-1][1].update(it)
        else: r.append([n, dict(it)])
    while len(r) > MAX: i = min(range(len(r) - 1), key=lambda i: taille(r[i][1]) + taille(r[i + 1][1])); r[i][1].update(r.pop(i + 1)[1])
    return {n: it for n, it in r}
def rendezvous(U, k=MAX):
    """les plus gros modules sont des centres (tailles arrondies) ; chaque petit va au centre avec qui il partage le plus, à recouvrement arrondi, puis par empreinte des noms, sans dépasser une charge"""
    import hashlib
    q = arrondi(2); L = sorted(U.items(), key=lambda x: (-arrondi(1.5)(taille(x[1])), x[0])); C = [[n, dict(it), arrondi(1.5)(taille(it))] for n, it in L[:k]]; base = {n: it for n, it in L[:k]}; tot = sum(arrondi(1.5)(taille(i)) for _, i in L); plafond = max(tot / k * 1.5, max(c[2] for c in C))
    for n, it in L[k:]:
        t = arrondi(1.5)(taille(it)); h = lambda c: hashlib.md5((c[0] + n).encode()).hexdigest(); ch = [c for c in C if c[2] + t <= plafond] or [min(C, key=lambda c: (c[2], c[0]))]
        c = max(ch, key=lambda c: (commun(base[c[0]], it, q), h(c))); c[1].update(it); c[2] += t
    return {c[0]: c[1] for c in C}
import hashlib
H = lambda n: hashlib.md5(n.encode()).hexdigest()
def bissection(bas=.35, haut=.65, seul=True, tri=lambda n: n, premier=True):
    def f(U):
        L = sorted(((n, it, taille(it)) for n, it in U.items()), key=lambda x: tri(x[0])); W = sum(x[2] for x in L); k = 1; R = []
        while k < MAX and W / (2 * k) >= MIN: k *= 2
        if seul and k > 1:
            gros = [x for x in L if x[2] >= W / k]; L = [x for x in L if x[2] < W / k]; R += [[x] for x in gros]; k = max(k - len(gros), 1)
        def coupe(L, k):
            if not L: return
            if k <= 1 or len(L) == 1: R.append(L); return
            W = sum(x[2] for x in L); c = 0; cand = []; p = []
            for i in range(1, len(L)): c += L[i - 1][2]; p.append((abs(c - W / 2), i, c)); (bas * W <= c <= haut * W) and cand.append((H(L[i][0]), i, c))
            i, c = min(cand)[1:] if cand else min(p)[1:]; g = min(max(round(k * c / W), 1), k - 1); coupe(L[:i], g); coupe(L[i:], k - g)
        coupe(L, k); V = {}
        for l in R:
            it = {}; [it.update(x[1]) for x in l]; V[l[0][0] if premier else max(l, key=lambda x: (arrondi(2)(x[2]), x[0]))[0]] = it
        return V
    return f
R = {"rustc": lambda U: fusionne(U, exact, exact, True), "noms stables": lambda U: fusionne(U, exact, exact, False), "arrondi 1,25": lambda U: fusionne(U, arrondi(1.25), arrondi(1.5), False), "arrondi 1,5": lambda U: fusionne(U, arrondi(1.5), arrondi(2), False), "arrondi 2": lambda U: fusionne(U, arrondi(2), arrondi(2), False), "arrondi 2 / 4": lambda U: fusionne(U, arrondi(2), arrondi(4), False),
     "par nom": par_nom, "bissection": bissection(), "bissect. nom du gros": bissection(premier=False), "bissect. .25": bissection(.25, .75), "bissect. sans seul": bissection(seul=False), "centres": rendezvous}
def une(c):
    ids = {}; av = None; S = {r: [0, 0, [], []] for r in R}; mini = tot = 0; vu = None
    for e in ET:
        f = f"{D}/{e}/{c}"
        if not os.path.exists(f): continue
        brut = open(f, "rb").read()
        if brut == vu: continue
        vu = brut; U = {n: {ids.setdefault(h, len(ids)): v for h, v in it.items()} for n, it in lit(f).items()}; t = sum(map(taille, U.values())); M = {}
        for r, g in R.items():
            V = g(U); M[r] = {n: hash(frozenset((h, *v) for h, v in it.items())) for n, it in V.items()}; T = {n: taille(it) for n, it in V.items()}; ts = sum(T.values())
            if t > 60000: S[r][2].append(max(T.values()) / (ts / len(T))); S[r][3].append(ts / t)
            if av: S[r][0] += sum(T[n] for n in V if av[0][r].get(n) != M[r][n]); S[r][1] += ts
        if av: mini += sum(taille(U[n]) for n in U if av[1].get(n) != U[n]); tot += t
        av = (M, U)
    return c, S, mini, tot
if __name__ == "__main__":
    import multiprocessing
    crates = sorted({f for e in ET for f in os.listdir(f"{D}/{e}")})
    with multiprocessing.Pool(int(os.environ.get("J", "8"))) as p: X = p.map(une, crates, chunksize=1)
    mini, tot = sum(x[2] for x in X), sum(x[3] for x in X); print(f"{len(crates)} crates, {len(ET)} versions ; modules touchés : {100 * mini / max(tot, 1):.1f} % du poids")
    for r in R:
        a, b = sum(x[1][r][0] for x in X), sum(x[1][r][1] for x in X); g = [v for x in X for v in x[1][r][2]]; d = [v for x in X for v in x[1][r][3]]; C = sorted(((x[1][r][0], x[0]) for x in X), reverse=True)[:4]
        print(f"{r:16} à refaire {100 * a / max(b, 1):5.1f} %   plus grosse unité {sum(g) / max(len(g), 1):.2f} × la moyenne (pire {max(g or [0]):.2f})   poids avec copies {sum(d) / max(len(d), 1):.3f}   " + " ".join(f"{k}:{v // 1000}k" for v, k in C))
