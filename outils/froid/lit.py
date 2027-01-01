"""lit.py <noms de res/…> : où partent les secondes d'un build à froid. -v : tout le chemin ; SIM : rejoue avec des pistes.
1. cœurs inoccupés, seconde par seconde, et ce qui tournait ; 2. le plus long chemin, remonté depuis la fin : crate par crate, étape par étape ; 3. le CPU par étape, sur toutes les crates."""
import collections, json, os, re, sys
W = os.path.dirname(os.path.abspath(__file__)); V = "-v" in sys.argv; noms = [a for a in sys.argv[1:] if a[0] != "-" and "=" not in a and a != "SIM"]
LLVM = {"codegen_module": "code", "codegen_module_optimize": "code", "codegen_module_perform_lto": "code", "codegen_module_part": "code", "codegen_copy_artifacts_from_incr_cache": "code"}
ETAPE = [("lire et dérouler", "parse_crate macro_expand_crate expand_crate configure_and_expand metadata_register_crate"), ("macros procédurales", "expand_proc_macro"), ("résoudre les noms", "resolve_crate late_resolve_crate finalize_imports finalize_macro_resolutions resolve_postprocess"),
    ("cohérence des impl", "coherence_checking coherent_trait"), ("vérifier les types", "type_check_crate wf_checking item_types_checking item_bodies_checking type_collecting"), ("emprunts", "MIR_borrow_checking MIR_effect_checking MIR_coroutine_by_move_body liveness_and_intrinsic_checking"),
    ("interface : calculer et écrire", "early_metadata generate_crate_metadata"), ("lints et divers", "misc_checking_1 misc_checking_2 misc_checking_3 lint_checking privacy_checking_modules module_lints AST_validation early_lint_checks write_dep_info hir_lowering drop_ast"),
    ("choisir le code", "monomorphization_collector partition_and_assert_distinct_symbols choose_backend"), ("produire le code", "codegen_crate finish_ongoing_codegen"), ("incrémental", "incr_comp_persist_dep_graph incr_comp_persist_result_cache serialize_dep_graph serialize_work_products incr_comp_finalize_session_directory incr_comp_encode_dep_graph_finish incr_comp_copy_cgu_workproducts"), ("lien", "link link_crate"), ("(mesure)", "self_profile_alloc_query_strings")]
QUI = {n: e for e, l in ETAPE for n in l.split()}
def lire(f):
    by = collections.defaultdict(list)
    for l in open(f):
        p, t, a, b, k, n, x = l.rstrip("\n").split("\t"); by[int(p)].append((int(a) / 1e6, int(b) / 1e6, t, n, x))
    return by
def principal(E): return min(E, key=lambda e: e[0])[2]
def etapes(r, E, a, b):
    """ce que fait le fil principal de r entre a et b : liste (étape, début, fin), d'après l'activité connue la plus profonde"""
    M = principal(E); P_ = []; pile = []; y = a
    def jusqua(t):
        nonlocal y
        t = min(t, b)
        if t > y: P_.append((next((QUI[n] for _, n in reversed(pile) if n in QUI), ("?" + pile[0][1]) if pile else "démarrer, entre deux"), y, t)); y = t
    for e in sorted((e for e in E if e[2] == M and e[1] > a and e[0] < b), key=lambda e: (e[0], -e[1])):
        while pile and pile[-1][0] <= e[0]: jusqua(pile[-1][0]); pile.pop()
        jusqua(max(e[0], a)); pile.append((e[1], e[3]))
    while pile: jusqua(pile[-1][0]); pile.pop()
    jusqua(b); return P_
def cle(src): return re.sub(r"^.*/registry/src/[^/]+/", "", src)
class B:
    def __init__(s, nom):
        s.x = x = json.load(open(f"{W}/res/{nom}.json")); s.E = lire(f"{W}/res/{nom}.tsv") if os.path.exists(f"{W}/res/{nom}.tsv") else {}; s.R = [r for r in x["rustc"] if "lien" not in r["sorte"]]; s.L = [r for r in x["rustc"] if "lien" in r["sorte"]]; s.a = x["debut"]; G = x["graphe"]["units"]
        # chaque unité du graphe : son rustc (même fichier, même sorte), ou un script lancé (durée donnée par --timings)
        libre = collections.defaultdict(list)
        for r in sorted(s.R, key=lambda r: r["debut"]): libre[os.path.basename(r["nom"]), "essai" in r["sorte"]].append(r)
        s.N = []; tim = collections.defaultdict(list)
        for u in x["timings"]: tim[u["name"], u.get("version")].append(u)
        for i, u in enumerate(G):
            n = dict(i=i, deps=[d["index"] for d in u["dependencies"]], genre=u["target"]["kind"][0], mode=u["mode"], r=None); m = re.search(r"([^/#@]+)[@#]([^@#]*)$", u["pkg_id"]); n["nom"] = u["target"]["name"]; n["pkg"] = re.sub(r"^.*[/#]", "", u["pkg_id"])
            if u["mode"] == "run-custom-build":
                p, v = (re.search(r"([^/#@]+)@([^@]+)$", u["pkg_id"]) or re.search(r"/([^/#]+)#(.*)$", u["pkg_id"])).groups(); t = [q for q in tim[p, v] if "run" in str(q.get("mode", "")) or "(run)" in str(q.get("target", ""))]; n["t"] = (s.a + t[0]["start"], s.a + t[0]["start"] + t[0]["duration"]) if t else None; n["nom"] = p + " (script)"
            else:
                c = [r for r in libre[u["target"]["name"].replace("-", "_"), u["mode"] == "test"] if r.get("pris") is None and (r["src"] == u["target"]["src_path"] or u["target"]["src_path"].endswith("/" + r["src"]))]
                o = [r for r in c if ("+opt" in r["sorte"]) == (u["profile"]["opt_level"] != "0")] or c; ck = [r for r in o if ("check" in r["sorte"]) == (u["mode"] == "check")] or o
                if ck: n["r"] = ck[0]; ck[0]["pris"] = i; n["t"] = (ck[0]["debut"], ck[0]["debut"] + ck[0]["mur"])
                else: n["t"] = None
            s.N.append(n)
        for n in s.N:  # quand ceux qui attendent peuvent partir : métadonnées, ou fin
            r = n["r"]; n["rmeta"] = n["t"][1] if n["t"] else None; md = [e for e in s.E.get(r["pid"], []) if e[3] == "generate_crate_metadata"] if r else []
            if md: n["rmeta"] = min(md[0][1], n["t"][1])
        s.manque = [n["nom"] for n in s.N if not n["t"]]; s.sans = [r["nom"] for r in s.R if r.get("pris") is None]
    def pret(s, n, pour):
        """quand n permet à pour de partir"""
        lie = pour["genre"] in ("bin", "proc-macro", "cdylib", "dylib", "custom-build", "test", "example", "bench") or pour["mode"] in ("test", "run-custom-build")
        return n["t"][1] if (lie and pour["mode"] != "check") or n["genre"] in ("proc-macro", "custom-build") or n["mode"] == "run-custom-build" else n["rmeta"]
    def chemin(s):
        C = []; tot = collections.Counter(); par = collections.Counter(); n = max((n for n in s.N if n["t"]), key=lambda n: n["t"][1]); t = n["t"][1]
        def but(k, a, b, d):
            if b - a > 1e-4: tot[k] += b - a; par[d] += b - a; C.append((a, b, k, d))
        but("Cargo, à la fin", t, s.x["fin"], "")
        while True:
            a = n["t"][0]; r = n["r"]
            if r is None: but("script : " + ("" if V else "durée"), a, t, n["nom"])
            else:
                E = s.E.get(r["pid"], []); cc = [e for e in E if e[3] in LLVM]; M = principal(E) if E else ""
                if not E: but("rustc", a, t, n["nom"])
                else:
                    for k, p, q in etapes(r, E, a, t): but(k, p, q, n["nom"])
            D = [s.N[d] for d in n["deps"] if s.N[d]["t"]]; D = [d for d in D if s.pret(d, n) <= a + .03]
            if not D: but("attend une place, sans dépendance" if a - s.a > .5 else "Cargo, au début", s.a, a, n["nom"]); break
            q = max(D, key=lambda d: s.pret(d, n)); but("attend une place", s.pret(q, n), a, f"{q['nom']} → {n['nom']}"); t = min(s.pret(q, n), a); n = q
        return sorted(C), tot, par
def rejoue(b, N, si=None):
    """le même build avec N cœurs : chaque rustc est un fil principal (jusqu'aux métadonnées, puis le reste) et son code en morceaux. si(étape, secondes, unité) -> secondes"""
    import heapq
    si = si or (lambda k, d, n: d); T = []; av = {}; ap = {}; suite = collections.defaultdict(list); reste = []
    def ajoute(d, deps): T.append(d); i = len(T) - 1; reste.append(len(deps)); [suite[q].append(i) for q in deps]; return i
    ordre = []; vu = set()
    def visite(i):
        if i in vu: return
        vu.add(i); [visite(d) for d in b.N[i]["deps"]]; ordre.append(i)
    sys.setrecursionlimit(10000); [visite(n["i"]) for n in b.N]
    for i in ordre:
        n = b.N[i]
        if not n["t"]: n["t"] = (b.a, b.a); n["rmeta"] = b.a
        r = n["r"]; deps = []
        for d in n["deps"]:
            q = b.N[d]; deps.append(ap[d] if b.pret(q, n) == q["t"][1] and q["rmeta"] != q["t"][1] else av[d] if b.pret(q, n) == q["rmeta"] else ap[d])
        E = b.E.get(r["pid"], []) if r else []
        if not E: av[i] = ap[i] = ajoute(si("script" if r is None else "rustc", n["t"][1] - n["t"][0], n), deps); continue
        M = principal(E); code = [e for e in E if e[3] in LLVM and e[2] != M]; f = lambda a, c: sum(si(k, q - p, n) for k, p, q in etapes(r, E, a, c) if k != "(mesure)")
        fin = n["t"][1]; der = max([e[1] for e in code], default=0); av[i] = ajoute(f(n["t"][0], n["rmeta"]), deps); deb = min([e[0] for e in code], default=fin); m = ajoute(f(n["rmeta"], min(fin, max(deb, n["rmeta"]))), [av[i]]); c = [ajoute(si("code", e[1] - e[0], n), [m]) for e in code]
        ap[i] = ajoute(f(max(der, deb, n["rmeta"]), fin) if code else 0, [m, *c])
    L = [0.0] * len(T)
    for i in range(len(T) - 1, -1, -1): L[i] = T[i] + max([L[j] for j in suite[i]], default=0)
    pret = [(-L[i], i) for i in range(len(T)) if not reste[i]]; heapq.heapify(pret); cours = []; t = 0; occ = 0
    while pret or cours:
        while pret and occ < N: _, i = heapq.heappop(pret); heapq.heappush(cours, (t + T[i], i)); occ += 1
        t, i = heapq.heappop(cours); occ -= 1
        for j in suite[i]:
            reste[j] -= 1
            if not reste[j]: heapq.heappush(pret, (-L[j], j))
    return t, max(L), sum(T)
def charge(b):
    C = b.x["coeurs"]; n = b.x["fils"]; r = collections.defaultdict(float)
    for p, q in zip(C, C[1:]):
        r[int((p[0] - b.a) * 2)] += q[1] - p[1]
    return [min(n, r[k] / .5) for k in range(int((b.x["fin"] - b.a) * 2) + 1)]
if __name__ == "__main__":
    for nom in noms:
        b = B(nom); x = b.x; c = charge(b); n = x["fils"]; duree = x["fin"] - b.a; print(f"\n=== {nom} : {duree:.2f} s sur {n} fils, CPU {sum(c) / 2:.0f} s, soit {sum(c) / 2 / duree:.1f} cœurs ; il faudrait {sum(c) / 2 / n:.1f} s si tous servaient ; rustc sans unité {b.sans[:5]}, unités sans rustc {len(b.manque)} {b.manque[:5]}")
        print("  cœurs occupés toutes les 0,5 s :", " ".join(f"{v:.0f}" for v in c))
        C, tot, par = b.chemin(); print("  chemin par étape :", "  ".join(f"{k} {v:.2f}" for k, v in tot.most_common(14))); print("  chemin par crate :", "  ".join(f"{k} {v:.2f}" for k, v in par.most_common(16)))
        if V: [print(f"     {p - b.a:6.2f} → {q - b.a:6.2f} {q - p:5.2f}  {k:28} {d}") for p, q, k, d in C if q - p > .03]
        if b.E:
            tout = collections.Counter(); locales = collections.Counter()
            for r in b.R:
                E = b.E.get(r["pid"], []); 
                if not E: continue
                for k, p, q in etapes(r, E, r["debut"], r["debut"] + r["mur"]): tout[k] += q - p
                M = principal(E); u = sum(e[1] - e[0] for e in E if e[3] in LLVM and e[2] != M); tout["code (autres fils)"] += u
            print(f"  secondes de tous les fils principaux, {len(b.R)} rustc :", "  ".join(f"{k} {v:.1f}" for k, v in tout.most_common(14)), f" | CPU des rustc {sum(r['cpu'] for r in b.R):.0f}, des liens {sum(r['cpu'] for r in b.L):.1f}")
            t, inf, som = rejoue(b, n); print(f"  rejoué : {t:.2f} s sur {n} cœurs ; {inf:.2f} s avec une infinité de cœurs ; travail {som:.0f} s")
            if "SIM" in sys.argv:
                for k in [e for e, _ in ETAPE if e != "(mesure)"] + ["code", "script", "démarrer, entre deux"]: q = rejoue(b, n, lambda e, d, u: d / 2 if e == k else d); i2 = rejoue(b, 999, lambda e, d, u: d / 2 if e == k else d); print(f"     {k:32} deux fois plus court : {q[0]:6.2f} s ({100 * (q[0] / t - 1):+5.1f} %), sans limite de cœurs {i2[1]:6.2f} s")
        print("  plus gros CPU :", "  ".join(f"{r['nom']} {r['cpu']:.1f}" for r in sorted(b.R, key=lambda r: -r["cpu"])[:12]))
