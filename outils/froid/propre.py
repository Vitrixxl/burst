"""propre.py <nom> [n] [crate] : temps propre de chaque requête et activité sur les fils principaux, avant les métadonnées (ce qui fait attendre les autres crates) et après ; et sous quelle étape"""
import collections, sys
import lit
b = lit.B(sys.argv[1]); N = int(sys.argv[2]) if len(sys.argv) > 2 else 40; seule = sys.argv[3] if len(sys.argv) > 3 else None
H = {"coherence_checking", "early_metadata", "generate_crate_metadata", "MIR_borrow_checking", "type_check_crate", "misc_checking_1", "misc_checking_3", "codegen_crate", "macro_expand_crate", "resolve_crate"}
P = [collections.Counter(), collections.Counter()]; X = collections.Counter(); I = collections.Counter(); nb = collections.Counter(); autres = collections.Counter()
for n in b.N:
    r = n["r"]
    if not r or not b.E.get(r["pid"]) or (seule and r["nom"] != seule): continue
    E = b.E[r["pid"]]; M = lit.principal(E); fils = collections.defaultdict(list)
    for e in E: fils[e[2]].append(e)
    for t, L in fils.items():
        pile = []
        for a, z, _, q, _ in sorted(L, key=lambda e: (e[0], -e[1])):
            while pile and pile[-1][1] <= a: pile.pop()
            d = z - a
            if t == M:
                k = 0 if a < n["rmeta"] else 1; ou = next((p[2] for p in reversed(pile) if p[2] in H), "-"); P[k][q] += d; X[q, ou] += d; nb[q] += 1
                if not any(p[2] == q for p in pile): I[q] += d
                if pile: P[0 if pile[-1][0] < n["rmeta"] else 1][pile[-1][2]] -= d; X[pile[-1][2], next((p[2] for p in reversed(pile[:-1]) if p[2] in H), "-")] -= d
            else:
                autres[q] += d
                if pile: autres[pile[-1][2]] -= d
            pile.append((a, z, q))
T = [sum(p.values()) for p in P]; print(f"avant les métadonnées {T[0]:.1f} s, après {T[1]:.1f} s ; autres fils {sum(autres.values()):.1f} s")
for q, v in (P[0] + P[1]).most_common(N): print(f"{P[0][q]:7.2f} avant {P[1][q]:6.2f} après  {nb[q]:8d} fois, avec ce qu'elle appelle {I[q]:7.2f}  {q:44} " + ", ".join(f"{ou} {w:.1f}" for (k, ou), w in X.most_common() if k == q and w > .05 * v)[:120])
print("autres fils :", ", ".join(f"{q} {v:.1f}" for q, v in autres.most_common(30)))
