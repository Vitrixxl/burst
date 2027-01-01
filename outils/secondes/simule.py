"""simule.py <noms…> [N=6,20] : rejoue chaque build mesuré avec N cœurs, d'après la durée de chaque étape de chaque unité, puis avec des pistes « et si ». D'abord vérifié à 6 cœurs contre la mesure."""
import heapq, json, os, sys, collections
from chemin import *
Ns = [int(n) for a in sys.argv[1:] if a.startswith("N=") for n in a[2:].split(",")] or [6, 20]; noms = [a for a in sys.argv[1:] if "=" not in a]
def taches(x, by, projet, si):
    """liste de (id, durée, dépend de) ; si : la piste"""
    R = [P(r, by[r["pid"]]) for r in x["rustc"] if r["pid"] in by]; T = {}; fr = si.get("frontal", 1); de = {}
    for i, p in enumerate(R):
        cc = p.cc[0] if p.cc else None; f = (cc[0] if cc else p.b) - p.a; rm = min(p.rmeta, p.b) - p.a; deps = [j for j, q in enumerate(R) if j != i and not q.bin and q.nom in DEPS[projet]["bin" if p.bin else "lib"].get(p.nom, [])]
        d0 = [((j, "fin") if p.bin else (j, "rmeta")) for j in deps]; meta = min(rm, f); T[i, "rmeta"] = (meta * fr, d0, "frontal"); T[i, "front"] = (max(0, f - meta) * fr, [(i, "rmeta")], "frontal")
        if not cc: T[i, "fin"] = (0, [(i, "front")], "lien"); continue
        ir = [e for e in p.E if e[3] == "codegen_module"]; op = [e for e in p.jobs if e[3] in ("module_cache_key", "codegen_module_optimize") and e[1] <= (max((q[0] for q in p.E if q[3] == "codegen_thin_generate_lto_work"), default=1e18))]; lt = [e for e in p.E if e[3] == "codegen_module_perform_lto"]; an = [e for e in p.E if e[3] == "codegen_thin_generate_lto_work"]
        for k, e in enumerate(ir): T[i, "ir", k] = ((e[1] - e[0]) * si.get("ir", 1), [(i, "front")], "IR")
        nomir = {e[4]: k for k, e in enumerate(ir)}; U = collections.defaultdict(float)
        for e in op: U[e[4]] += e[1] - e[0]
        for u, d in U.items(): T[i, "op", u] = (d * (si.get("un", 1) if d > .1 else 1), [(i, "ir", nomir[u])] if u in nomir else [(i, "front")], "LLVM 1")
        avant = [k for k in T if k[0] == i and k[1] in ("ir", "op")] or [(i, "front")]; T[i, "an"] = (sum(e[1] - e[0] for e in an), avant, "analyse")
        for e in lt:
            I = [q for q in p.E if q[2] == e[2] and q[0] >= e[0] - 1e-4 and q[1] <= e[1] + 1e-4]; o = sum(q[1] - q[0] for q in I if q[3] == "LLVM_module_codegen_emit_obj"); l = sum(q[1] - q[0] for q in I if q[3] == "LLVM_lto_optimize"); d = e[1] - e[0]; reste = max(0, d - o - l); K = si.get("couper", 1); E = si.get("emettre", 1)
            if l < .02: T[i, "lto", e[4], 0] = (d, [(i, "an")], "LLVM 2"); continue
            for k in range(K):
                a = (i, "lto", e[4], k); T[a] = (reste * (1 if K == 1 else .5) + l * (1.15 if K > 1 else 1) / K + (o / K if E == 1 else 0), [(i, "an")], "LLVM 2")
                if E > 1:
                    for q in range(E): T[i, "emet", e[4], k, q] = (o * 1.05 / K / E, [a], "code machine")
        for e in [q for q in p.E if q[3] == "codegen_module_part"]:
            u = e[4].rsplit(".", 1)[0]; a = next((k for k in T if k[0] == i and k[1] == "lto" and k[2] == u), (i, "an")); T[i, "emet", e[4]] = (e[1] - e[0], [a], "LLVM 2, morceau")
        L = p.link[0] if p.link else None; T[i, "fin"] = (((p.b - L[0]) if L else .02), [k for k in T if k[0] == i and k[1] in ("lto", "emet", "an", "op", "ir")], "lien")
    return T
def joue(T, N):
    suiv = collections.defaultdict(list); r = {}
    for k, (d, a, s) in T.items():
        a = set(q for q in a if q in T); r[k] = len(a); [suiv[q].append(k) for q in a]
    L = {}
    def ch(k):
        if k not in L: L[k] = T[k][0] + max([ch(j) for j in suiv[k]] or [0])
        return L[k]
    sys.setrecursionlimit(20000); [ch(k) for k in T]; pret = [(-L[k], str(k), k) for k in T if not r[k]]; heapq.heapify(pret); cours = []; t = 0; occ = 0; cause = {}; fini = {}
    while pret or cours:
        while pret and occ < N: _, _, k = heapq.heappop(pret); heapq.heappush(cours, (t + T[k][0], str(k), k)); occ += 1
        t, _, k = heapq.heappop(cours); occ -= 1; fini[k] = t
        for j in suiv[k]:
            r[j] -= 1
            if not r[j]: heapq.heappush(pret, (-L[j], str(j), j)); cause[j] = k
    c = collections.Counter(); k = max(fini, key=fini.get)
    while k is not None: c[T[k][2]] += T[k][0]; k = cause.get(k)
    c["file d'attente"] = t - sum(c.values()); return t, c
SI = {"tel quel": {}, "code machine en 8": dict(emettre=8), "2e passage coupé en 4": dict(couper=4), "1er et 2e passages coupés en 4": dict(couper=4, un=.35), "frontal et IR ÷ 3": dict(frontal=.33, ir=.33), "2e coupé en 4 + frontal ÷ 3": dict(couper=4, frontal=.33, ir=.33), "2e en 4, émission en 4, frontal ÷ 3": dict(couper=4, emettre=4, frontal=.33, ir=.33)}
if __name__ == "__main__":
    for nom in noms:
        projet = next(p for p in DEPS if nom.endswith(p)); S = collections.defaultdict(float); C = {n: collections.Counter() for n in Ns}; mur = 0; n = 0
        for l in open(f"{W}/res/{nom}.jsonl"):
            x = json.loads(l); f = f"{W}/res/{nom}-{x['etape']}.tsv"
            if (x["etape"] == "-") != bool(os.environ.get("FROID")) or not os.path.exists(f): continue
            by = lire(f); n += 1; mur += x["mur"]
            for s, si in SI.items():
                T = taches(x, by, projet, si)
                for N in Ns:
                    t, c = joue(T, N); S[s, N] += t
                    if not si: C[N] += c
        print(f"\n{nom} : {n} builds ; mesuré {mur / n:.2f} s\n" + " " * 38 + "".join(f"{N:>7} cœurs" for N in Ns))
        for s in SI: print(f"   {s:35}" + "".join(f"{S[s, N] / n:7.2f} {100 * (S[s, N] / S['tel quel', N] - 1):+4.0f} %" for N in Ns))
        for N in Ns: print(f"   chemin à {N} cœurs : " + "  ".join(f"{k} {v / n:.2f}" for k, v in C[N].most_common()))
