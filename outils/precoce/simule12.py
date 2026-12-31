"""simule12.py <build.json> <check.json> : durées de la chaîne optimisée, 20 cœurs ; temps et RAM selon le nombre de places données à Cargo (-j), avec et sans interface précoce."""
import sys; a = sys.argv[1:]; s_ = open("simule10.py").read().split("exec(c5); print(")[0]; sys.argv = ["x", *a[:2], "20"]; exec(s_); N = 20
c7 = c5.replace("len(actif) >= N:", "len(actif) >= SLOTS:").replace("def ordonnance5", "def ordonnance7"); exec(c7); print(D["projet"])
for nom, k, I in (("sans interface", 0, 0), ("avec interface", 4, .3)):
    l = []
    for SLOTS in (20, 18, 16, 14, 12):
        t, o, p, r = ordonnance7(morceaux(1 if I else 0, I), N, chn, k, [0, 0], 99); l.append(f"-j{SLOTS} {t:5.1f} s/{r:4.0f} Mo")
    print(f"  {nom:16} " + "   ".join(l))
