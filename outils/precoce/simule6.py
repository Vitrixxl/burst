"""simule6.py <build.json> <check.json> [cœurs] : l'ordre de lancement avec les coûts que Cargo estime (taille des sources), contre les vraies durées. Ordre : « total » = somme de tout ce qui en dépend (aujourd'hui), « chaîne » = plus longue chaîne."""
import os, sys; a = sys.argv[1:]; NC = int(a[2]) if len(a) > 2 else 20; s_ = open("simule4.py").read().split('print(D["projet"], N')[0]; sys.argv = ["x", a[0], a[1]]; exec(s_); N = NC
def taille(d, ext):
    t = 0
    for r, _, F in os.walk(d):
        for f in F:
            if f.endswith(ext): t += os.path.getsize(r + "/" + f)
    return t
cache = {}
def est(i, C):
    g = G[i]; src = g["target"]["src_path"]; k = g["target"]["kind"][0]; pkg = os.path.dirname(src); racine = pkg
    while racine != "/" and not os.path.exists(racine + "/Cargo.toml"): racine = os.path.dirname(racine)
    if g["mode"] == "run-custom-build":
        if not C: return 20000
        bs = next((d["index"] for d in g["dependencies"] if G[d["index"]]["target"]["kind"][0] == "custom-build"), None); noms = {pv(G[d["index"]]["pkg_id"])[0] for d in G[bs]["dependencies"]} if bs is not None else set()
        return 20000 + (cache.setdefault(("c", racine), taille(racine, (".c", ".cc", ".cpp", ".cxx", ".S", ".s", ".asm"))) if noms & {"cc", "cmake"} else 0)
    return 20000 + (os.path.getsize(src) if k == "custom-build" else cache.setdefault(("r", pkg), taille(pkg, ".rs")))
def ordres(C):
    c = [est(i, C) for i in range(n)]; inv = [[] for _ in range(n)]
    for i, u in enumerate(U):
        for d in u["deps"]: inv[d["index"]].append(i)
    o = topo(); chn = [0] * n; tot = [None] * n
    for i in reversed(o): chn[i] = c[i] + max((chn[j] for j in inv[i]), default=0); tot[i] = {i}.union(*(tot[j] for j in inv[i])) if inv[i] else {i}
    return chn, [sum(c[j] for j in t) for t in tot], c
def avec(rang, L, I):
    S = morceaux(L, I); src = __import__("inspect").getsource(ordonnance) if False else None
    return ordonnance2(S, N, rang)
code = s_[s_.index("def ordonnance("):s_.index("def longue(")]; code = code.replace("def ordonnance(S, N):", "def ordonnance2(S, N, rang):").replace("sorted(pret, key=lambda x: -ch[x])", "sorted(pret, key=lambda x: -(rang[x[0]] if rang else ch[x]))"); exec(code)
print(D["projet"], N, "cœurs ; mesuré %.1f s" % D["fin"])
for nom, r in [("vraies durées, chaîne", None), ("estimés, total (aujourd'hui)", ordres(False)[1]), ("estimés, chaîne", ordres(False)[0]), ("estimés + C, total", ordres(True)[1]), ("estimés + C, chaîne", ordres(True)[0])]:
    print(f"  {nom:32} aujourd'hui {avec(r, 0, 0)[0]:5.1f} s   avec interface {avec(r, 1, .3)[0]:5.1f} s")
if "-v" in a:
    ch, to, c = ordres(True); 
    for i in sorted(range(n), key=lambda i: -ch[i])[:14]: print("   ", U[i]["nom"], ch[i] // 1000, c[i] // 1000, "%.1f s" % sum(base[i]))
