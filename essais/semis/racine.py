#!/usr/bin/env python3
"""racine.py <chaîne> : le même modèle, mais dont l'espace de travail est à la racine du dépôt git, sans crate au dehors. Combien de crates sont refaites, et le programme est-il celui d'un build à froid ?"""
import sys, os, shutil, subprocess, tempfile
sys.argv = [sys.argv[0], sys.argv[1]]; exec(open(os.path.dirname(os.path.abspath(__file__)) + "/semis.py").read().split("def cas(nom):")[0])
base = tempfile.mkdtemp(prefix="semis-racine-", dir=o.ou); p = Arbre(base + "/principal", ""); shutil.copytree(ICI + "/modele/rust", p.d); shutil.copytree(ICI + "/modele/donnees", p.d + "/donnees")
open(p.d + "/.gitignore", "w").write("target\ndist\n"); 
def f(nom, x, y):
    t = open(f"{p.d}/{nom}").read(); assert x in t, (nom, x); open(f"{p.d}/{nom}", "w").write(t.replace(x, y))
f("milieu/src/lib.rs", "../../../donnees", "../../donnees"); f("genere/build.rs", "../../donnees", "../donnees"); f("ecrit/build.rs", "../../dist", "../dist"); f("ecrit/src/lib.rs", "../../../dist", "../../dist"); f("prog/Cargo.toml", 'partage = { path = "../../partage" }\n', ""); f("prog/src/main.rs", "partage::ou()", '"-"'); f("prog/src/main.rs", '        Some("partage") => drop(partage::partage(&[1])),\n', "")
for c in (["git", "init", "-q"], ["git", "add", "-A"], ["git", "commit", "-qm", "x"]): sh(c, p.d)
r = p.cargo("build", "--workspace"); assert r["code"] == 0, r["err"] + "".join(r["mess"])
n = Arbre(base + "/neuf", ""); sh(["git", "worktree", "add", "-q", "--detach", n.d], p.d); faites, pb = compare(n, p, "neuf", "debug", [])
attendu = [c for c in ("avecenv", "chemin", "ecrit", "genere", "modeles", "prog", "pur", "sansdecl")]
print(f"espace de travail à la racine : {len(faites)} crates refaites : {' '.join(faites)}  {'OK' if not pb and faites == attendu else 'ÉCHEC'}"); [print("  ", x[:1500]) for x in pb]; shutil.rmtree(base); sys.exit(bool(pb or faites != attendu))
