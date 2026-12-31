"""simule7.py <build.json> <check.json> [cœurs] : combien de crates en avance faut-il ? Seules les plus urgentes partent, au plus k à la fois."""
import sys; a = sys.argv[1:]; NC = int(a[2]) if len(a) > 2 else 20; s_ = open("simule6.py").read().split('print(D["projet"], N, "cœurs ;')[0]; sys.argv = ["x", a[0], a[1], str(NC)]; exec(s_); N = NC
chn = ordres(True)[0]
c2 = code.replace("def ordonnance2(S, N, rang):", "def ordonnance3(S, N, rang, k_max, stats):")
c2 = c2.replace("            if len(actif) >= N: break\n", '''            if len(actif) >= N: break
            if k == 0 and any(any(e not in vus for e in set(q)) for _, _, q, _ in S[i][1:]):
                en_avance = sum(1 for j in dem if any(any(e not in vus for e in set(q)) for _, _, q, _ in S[j][pos[j] + (j in actif):]))
                reste = max([rang[j] for j in range(len(S)) if pos[j] == 0 and j not in actif and j not in dem] or [0])
                if en_avance >= k_max or rang[i] * 2 < reste: continue
                stats[0] = max(stats[0], en_avance + 1); stats[1] += 1
''').replace("                for nom in noms:\n", "                for nom in noms:\n                    vus.add((i, nom))\n").replace("    pos = [0] * len(S);", "    vus = set(); pos = [0] * len(S);")
exec(c2)
print(D["projet"], N, "cœurs")
for k in (0, 1, 2, 3, 4, 6, 10, 99):
    st = [0, 0]; t = ordonnance3(morceaux(1, .3), N, chn, k, st)[0]; print(f"  au plus {k:2d} en avance : {t:5.1f} s   (vu {st[0]}, {st[1]} départs en avance)")
