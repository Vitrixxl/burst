"""simule11.py <build.json> <check.json> [cœurs] : un budget de RAM. Une crate qui n'est pas parmi les 4 plus urgentes ne part que si la RAM prévue tient dans le budget. Prévision : vraie, ou d'après la taille des sources."""
import sys; a = sys.argv[1:]; s_ = open("simule10.py").read().split("exec(c5); print(")[0]; sys.argv = ["x", *a]; exec(s_); N = NC
taille_ = ordres(True)[2]; EST = [30 + min(330, 50 + 45 * (t / 1e6)) if (u.get("r") and u.get("lib")) else 45 for u, t in zip(U, taille_)]
c6 = c5.replace("            if k == 0 and len(actif) >= places:", "            if k == 0 and dem and sum(PREV[j] * (1 if j in actif else .45) for j in dem) + PREV[i] > BUDGET:").replace("def ordonnance5", "def ordonnance6"); exec(c6)
print(D["projet"], N, "cœurs")
for prev in ("vraie", "estimée"):
    PREV = RAM if prev == "vraie" else EST
    for nom, k, I in (("sans interface", 0, 0), ("avec interface", 4, .3)):
        l = []
        for BUDGET in (99999, 2600, 2200, 1900, 1600, 1300, 1000):
            st = [0, 0]; t, o, p, r = ordonnance6(morceaux(1 if I else 0, I), N, chn, k, st, 99); l.append(f"{t:5.1f} s/{r:4.0f}")
        print(f"  RAM {prev:8} {nom:16} " + "  ".join(l))
