"""chemin.py <noms de res/…> : pour chaque build, le plus long chemin remonté depuis la fin : où sont passées les secondes d'attente. -v : tout le chemin d'un build. SIM=6,20 : rejoue avec N cœurs"""
import collections, glob, json, os, sys
W = os.path.dirname(os.path.abspath(__file__)); V = "-v" in sys.argv; noms = [a for a in sys.argv[1:] if a != "-v"]
DEPS = json.load(open(W + "/deps.json"))
SORTE = {"codegen_module": "IR", "codegen_module_optimize": "LLVM, 1er passage", "codegen_module_perform_lto": "LLVM, 2e passage", "codegen_module_part": "LLVM, 2e passage : morceau", "module_cache_key": "clé du cache", "codegen_thin_generate_lto_work": "analyse ThinLTO"}
def lire(f):
    by = collections.defaultdict(list)
    for l in open(f):
        p, t, a, b, k, n, x = l.rstrip("\n").split("\t"); by[int(p)].append((int(a) / 1e6, int(b) / 1e6, t, n, x))
    return by
class P:
    def __init__(s, r, E):
        s.r = r; s.nom = r["nom"]; s.a = r["debut"]; s.b = s.a + r["mur"]; s.E = E; s.bin = r["type"] == "bin"; g = lambda n: [e for e in E if e[3] == n]
        s.cc = g("codegen_crate"); s.link = g("link_crate"); s.md = g("generate_crate_metadata"); s.rmeta = s.md[0][1] if s.md else s.b
        s.jobs = sorted([e for e in E if e[3] in SORTE and not (e[3] == "module_cache_key" and any(o[2] == e[2] and o[3] in ("codegen_module_optimize", "codegen_module_perform_lto", "codegen_module_part") and o[0] <= e[0] and e[1] <= o[1] for o in E))], key=lambda e: e[1])
def morceaux(p, t, s, but):
    """remonte de t à s dans le rustc p ; but(sorte, a, b, détail)"""
    dans = lambda n, a, b: [e for e in p.E if e[3] == n and e[0] >= a - 1e-4 and e[1] <= b + 1e-4]
    if p.link and p.link[0][0] < t:
        L = p.link[0]; but("fin de rustc", L[1], t, ""); rl = [e for e in p.E if e[3] == "run_linker"]
        if rl: but("lien : autour", rl[0][1], L[1], ""); but("lien : mold", rl[0][0], rl[0][1], p.nom); but("lien : autour", L[0], rl[0][0], "")
        else: but("lien : autour", L[0], L[1], "rlib")
        t = L[0]
    f = p.cc[0][0] if p.cc else s
    while t > f + 1e-3 and p.cc:
        c = [e for e in p.jobs if e[1] <= t + 3e-3 and e[0] < t - 1e-4]
        if not c or c[-1][1] <= f: but("autour du code", f, t, ""); t = f; break
        e = max(c, key=lambda e: e[1])
        if t - e[1] > 0: but("autour du code", e[1], t, "")
        a = max(e[0], f); q = min(e[1], t)
        if e[3] == "codegen_module_perform_lto":
            I = [x for x in p.E if x[2] == e[2] and x[0] >= e[0] - 1e-4 and x[1] <= e[1] + 1e-4]; imp = sum(x[1] - x[0] for x in I if x[3] == "LLVM_thin_lto_import"); cle = sum(x[1] - x[0] for x in I if x[3] == "module_cache_key"); m = [x for x in I if x[3] == "LLVM_module_codegen_emit_obj"]; o = sum(x[1] - x[0] for x in m); r = max(0, q - a - imp - cle - o)
            y = q
            for n, d in (("LLVM, 2e passage : code machine", o), ("LLVM, 2e passage : optimiser", r), ("clé du cache", cle), ("LLVM, 2e passage : importer", imp)):
                if d > 0: but(n, y - d, y, e[4]); y -= d
        else: but(SORTE[e[3]], a, q, e[4])
        t = a
    if t > s:
        # le frontal : ce que fait le fil principal
        M = p.cc[0][2] if p.cc else (p.md[0][2] if p.md else p.E[0][2]); E = sorted([e for e in p.E if e[2] == M and e[0] < t and e[3] not in SORTE], key=lambda e: (e[0], -e[1])); fin = s; haut = []
        for e in E:
            if e[0] >= fin - 1e-5: haut.append(e); fin = e[1]
        n = lambda x: "frontal : lire, dérouler, résoudre" if x in ("parse_crate", "macro_expand_crate", "expand_crate", "resolve_crate", "early_lint_checks", "configure_and_expand", "setup_global_ctxt") else "frontal : collecte et métadonnées" if x in ("generate_crate_metadata", "monomorphization_collector", "exported_symbols", "finalize_monomorphization") else "frontal : vérifier" if x in ("type_check_crate", "MIR_borrow_checking", "MIR_effect_checking", "misc_checking_1", "misc_checking_2", "misc_checking_3", "coherence_checking", "wf_checking", "liveness_and_intrinsic_checking", "MIR_coroutine_by_move_body", "layout_testing", "drop_ast", "cleanup", "lint_checking", "privacy_checking_modules") else "frontal : autour"
        y = min(t, haut[-1][1]) if haut else t
        if t > y: but("frontal : autour", y, t, "")
        for e in reversed(haut):
            if e[1] < y: but("frontal : autour", e[1], y, "")
            but(n(e[3]), max(e[0], s), min(e[1], y), e[3]); y = max(e[0], s)
        if y > s: but("frontal : autour", s, y, "")
def chemin(x, by, projet):
    R = [P(r, by[r["pid"]]) for r in x["rustc"] if r["pid"] in by]; tot = collections.Counter(); C = []
    def but(n, a, b, d):
        if b > a: tot[n] += b - a; C.append((a, b, n, d))
    if not R: return tot, C, R
    p = max(R, key=lambda p: p.b); but("Cargo", p.b, x["fin"], ""); t = p.b
    while True:
        C.append((p.a, t, "@", p.nom + (" (programme)" if p.bin else ""))); morceaux(p, t, p.a, but); D = [q for q in R if q is not p and not q.bin and q.nom in DEPS[projet]["bin" if p.bin else "lib"].get(p.nom, [])]
        pret = lambda q: q.b if p.bin else min(q.rmeta, q.b); D = [q for q in D if pret(q) <= p.a + .02]
        if not D: but("Cargo", x["debut"], p.a, "début"); break
        q = max(D, key=pret); but("attente entre deux crates", pret(q), p.a, f"{q.nom} -> {p.nom}"); p, t = q, min(pret(q), p.a)
    return tot, C, R
if __name__ == "__main__":
    G = collections.Counter()
    for nom in noms:
        projet = next(p for p in DEPS if nom.endswith(p)); T = collections.Counter(); n = 0
        for l in open(f"{W}/res/{nom}.jsonl"):
            x = json.loads(l); f = f"{W}/res/{nom}-{x['etape']}.tsv"
            if x["etape"] == "-" or not os.path.exists(f): continue
            tot, C, R = chemin(x, lire(f), projet); T += tot; n += 1; s = sum(tot.values())
            print(f"{nom} {x['etape']:8} mur {x['mur']:6.2f} chemin {s:6.2f} | " + "  ".join(f"{k} {v:.2f}" for k, v in tot.most_common(7)))
            if V:
                for a, b, k, d in sorted(C): (print(f"      --- {d}") if k == "@" else print(f"      {a - x['debut']:7.2f} -> {b - x['debut']:7.2f} {b - a:6.2f} {k} {d[-50:]}") if b - a > .03 else None)
        if n: print(f"\n{nom} : {n} builds, moyenne {sum(T.values()) / n:.2f} s\n" + "\n".join(f"   {v / n:6.2f} s {100 * v / sum(T.values()):5.1f} %  {k}" for k, v in T.most_common()) + "\n")
