"""simule10.py <build.json> <check.json> [cœurs] : temps contre RAM. Les crates qui ne sont pas urgentes n'ont droit qu'à S places ; RAM = somme de ce que chaque rustc a pris au plus (moins 95 Mo partagés)."""
import sys; a = sys.argv[1:]; NC = int(a[2]) if len(a) > 2 else 20; s_ = open("simule7.py").read().split('print(D["projet"], N, "cœurs")')[0]; sys.argv = ["x", a[0], a[1], str(NC)]; exec(s_); N = NC
RAM = [max(10, (u.get("r") or {}).get("ram", 40) - 95) if u.get("r") else 15 for u in U]
c5 = c2.replace("def ordonnance3(S, N, rang, k_max, stats):", "def ordonnance5(S, N, rang, k_max, stats, places):\n    pic = [0, 0.0]")
c5 = c5.replace("            if len(actif) >= N: break\n", '''            if len(actif) >= N: break
            if k == 0 and len(actif) >= places:
                autres_ = sorted([rang[j] for j in range(len(S)) if (pos[j] == 0 and j not in actif and att[j][0] == 0) or j in actif], reverse=True)
                if not (rang[i] >= autres_[min(3, len(autres_) - 1)]): continue
''').replace("        c = sum(S[i][k][1]", "        m = sum(RAM[i] * (.45 if i not in actif else .55 if actif[i][0] == 0 and len(S[i]) > 1 else 1) for i in dem); pic[0] = max(pic[0], m)\n        c = sum(S[i][k][1]").replace("    return t, occ / t, pmax", "    return t, occ / t, pmax, pic[0]")
exec(c5); print(D["projet"], N, "cœurs")
for nom, k, I in (("sans interface", 0, 0), ("avec, 4 en avance", 4, .3)):
    for places in (20, 15, 13, 11, 9, 7):
        if places > N: continue
        st = [0, 0]; t, o, p, r = ordonnance5(morceaux(1 if I else 0, I), N, chn, k, st, places); print(f"  {nom:20} {places:2d} places pour les autres : {t:5.1f} s, RAM {r:5.0f} Mo")
