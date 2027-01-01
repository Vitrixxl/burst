"""pistes.py <profil avec requêtes> <N> : rejoue le build en déplaçant ou en retirant du travail. Le travail des aides, que le rejeu ne connaît pas, est compté en réduisant les cœurs (calé sur la mesure)."""
import collections, heapq, sys
import lit
b = lit.B(sys.argv[1]); N = int(sys.argv[2]); mur = b.x["fin"] - b.a; GROSSE = sys.argv[3] if len(sys.argv) > 3 else None
# pour chaque rustc : secondes du fil principal avant les métadonnées, par raison
D = {}
for n in b.N:
    r = n["r"]; E = b.E.get(r["pid"]) if r else None
    if not E: continue
    M = lit.principal(E); pile = []; c = collections.Counter(); propre = collections.Counter()
    for a, z, t, q, _ in sorted((e for e in E if e[2] == M), key=lambda e: (e[0], -e[1])):
        while pile and pile[-1][1] <= a: pile.pop()
        noms = [p[2] for p in pile]
        if a < n["rmeta"]:
            if "has_ffi_unwind_calls" == q and "generate_crate_metadata" in noms and "has_ffi_unwind_calls" not in noms: c["panique"] += z - a
            if q == "typeck_root" and "early_metadata" in noms and not {"generate_crate_metadata", "coherence_checking", "typeck_root"} & set(noms): c["fermetures"] += z - a
            if "coherence_checking" in noms or q == "coherence_checking":
                propre[q] += z - a
                if pile and (pile[-1][2] in propre): propre[pile[-1][2]] -= z - a
            if q == "generate_crate_metadata": c["écrire"] += z - a
        pile.append((a, z, q))
    c["règles"] = sum(max(0, propre[q]) for q in ("coherence_checking", "check_type_wf", "check_well_formed", "compare_impl_item", "specialization_graph_of", "coherent_trait", "evaluate_obligation", "implied_outlives_bounds", "check_mod_type_wf", "crate_inherent_impls_overlap_check", "type_op_prove_predicate")); D[n["i"]] = c
print(sys.argv[1], f"mesuré {mur:.2f} s ; à déplacer, somme sur toutes les crates :", {k: round(sum(c[k] for c in D.values()), 1) for k in ("panique", "fermetures", "règles", "écrire")}, "| ces crates en check :", sum(1 for n in b.N if n["r"] and "check" in n["r"]["sorte"]))
def joue(N, avant=lambda n, d: d, apres=lambda n, d: d, debut=lambda n, d: d):
    av, ap, T, reste, suite = {}, {}, [], [], collections.defaultdict(list)
    def ajoute(d, deps): T.append(max(d, 0)); i = len(T) - 1; reste.append(len(deps)); [suite[q].append(i) for q in deps]; return i
    ordre, vu = [], set(); sys.setrecursionlimit(10000)
    def visite(i):
        if i in vu: return
        vu.add(i); [visite(d) for d in b.N[i]["deps"]]; ordre.append(i)
    [visite(n["i"]) for n in b.N]
    for i in ordre:
        n = b.N[i]; t = n["t"] or (b.a, b.a); m = n["rmeta"] or b.a; deps = [ap[d] if b.pret(b.N[d], n) == b.N[d]["t"][1] else av[d] for d in n["deps"] if b.N[d]["t"]]
        av[i] = ajoute(avant(n, m - t[0]), deps); ap[i] = ajoute(apres(n, t[1] - m), [av[i]])
    L = [0.0] * len(T)
    for i in range(len(T) - 1, -1, -1): L[i] = T[i] + max([L[j] for j in suite[i]], default=0)
    pret = [(-L[i], i) for i in range(len(T)) if not reste[i]]; heapq.heapify(pret); cours = []; t = 0; occ = 0
    while pret or cours:
        while pret and occ < N: _, i = heapq.heappop(pret); heapq.heappush(cours, (t + T[i], i)); occ += 1
        t, i = heapq.heappop(cours); occ -= 1
        for j in suite[i]:
            reste[j] -= 1
            if not reste[j]: heapq.heappush(pret, (-L[j], j))
    return t, max(L)
cale = min(range(4, N + 1), key=lambda k: abs(joue(k)[0] - mur)); base = joue(cale)[0]; print(f"  rejoué {base:.2f} s avec {cale} places pour les fils principaux, {joue(cale)[1]:.2f} s sans limite")
check = lambda n: n["r"] and "check" in n["r"]["sorte"]; part = lambda *k: (lambda n: sum(D.get(n["i"], {}).get(q, 0) for q in k) if check(n) else 0)
def dit(nom, c=cale, **k): t, l = joue(c, **k); print(f"  {nom:78} {t:5.2f} s ({100 * (t / base - 1):+5.1f} %)   sans limite {l:5.2f} s")
def deplace(*k): p = part(*k); return dict(avant=lambda n, d: d - p(n), apres=lambda n, d: d + p(n))
dit("stratégie de panique calculée après les métadonnées", **deplace("panique")); dit("+ fermetures vérifiées après", **deplace("panique", "fermetures")); dit("+ règles (wf, impl, cohérence) après", **deplace("panique", "fermetures", "règles"))
rus = lambda n: n["r"] is not None
dit("rustc déjà démarré : 12 ms de moins avant, 5 après", avant=lambda n, d: d - .012 * rus(n), apres=lambda n, d: d - .005 * rus(n))
p = part("panique", "fermetures", "règles"); dit("les deux", avant=lambda n, d: d - p(n) - .012 * rus(n), apres=lambda n, d: d + p(n) - .005 * rus(n)); dit("les deux, et 10 % de CPU en moins partout", cale + round(.1 * cale), avant=lambda n, d: d - p(n) - .012 * rus(n), apres=lambda n, d: d + p(n) - .005 * rus(n))
