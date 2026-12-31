#!/usr/bin/env python3
"""partage.py <chaîne> [options de relier.py] : les programmes d'essai reliés à des bibliothèques partagées doivent dire et faire exactement ce que font ceux d'un
build à froid ordinaire (CARGO_SHARED_TESTS=0) : sorties, paniques, piles d'appels, messages du compilateur et de l'éditeur de liens. Tous les cas de relier.py, sur le
même espace de travail, sauf la comparaison octet par octet des programmes d'essai, qui n'a plus de sens.

Compte ce que l'essai traverse : programmes reliés aux bibliothèques, repris sans éditeur de liens, ou renvoyés au lien ordinaire, et pourquoi."""
import collections, glob, os, re, sys
ICI = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + "/relier"; s = open(ICI + "/relier.py").read()
def change(x, y, n=1):
    global s
    assert s.count(x) == n, (x, s.count(x)); s = s.replace(x, y)
change('ICI = os.path.dirname(os.path.abspath(__file__)); ', '')
change('env = dict(ENV, CARGO_TARGET_DIR=f"{s.d}/{cible}"', 'env = dict(ENV, CARGO_TARGET_DIR=f"{s.d}/{cible}", **({"CARGO_SHARED_TESTS": "0"} if cible == "froid" else {"RUSTC_SHARED_LINK_LOG": s.journal})')
change('prefix="relier-"', 'prefix="partage-"'); change('s.nom = nom; s.saute = True;', 's.nom = nom; s.saute = True; s.journal = tempfile.mktemp(prefix="partage-", suffix=".log"); JOURNAUX.append(s.journal);')
change('for n, p in prog.items()}\n', 'for n, p in prog.items() if "(essais)" not in n and n != "integration"}\n')
change('env={"RUST_BACKTRACE": "0"}', 'env={"RUST_BACKTRACE": "1"}')
s = s.replace("sys.exit(bool(mauvais))", "")
JOURNAUX = []; exec(compile(s, ICI + "/relier.py", "exec"))
C = collections.Counter(); P = collections.Counter()
for j in JOURNAUX:
    if not os.path.exists(j): continue
    for l in open(j):
        x = l.rstrip("\n").split("\t"); C[x[0]] += 1
        if x[0] == "static": P[re.sub(r"/\S+|[0-9a-f]{16}", "…", x[2])[:150]] += 1
    os.unlink(j)
print("programmes d'essai :", ", ".join(f"{n} {k}" for k, n in C.most_common()) or "AUCUN par le nouveau chemin")
for k, n in P.most_common(12): print(f"   lien ordinaire, {n} fois : {k}")
sys.exit(bool(mauvais) or not C["linked"])
