# Essais du semis (premier build d'un worktree neuf, à partir de son voisin)

- `semis.py <chaîne> [-j N] [--fils N] [-k filtre] [--magasin] [--garde]` : une soixantaine de situations sur `modele/`. Le worktree neuf est comparé à un build à froid fait au même endroit, sans semis ni magasin :
  programmes, paniques, piles, points d'arrêt, messages, `cargo test`, `cargo check`. Puis après une modification, puis sans le voisin, qui ne doit pas avoir changé d'un octet. Rien ne doit citer le voisin.
  `--magasin` ajoute un registre de crates piégées (`../magasin/registre.py`), un paquet rustiné et un magasin propre à chaque cas.
- `racine.py <chaîne>` : l'espace de travail est la racine du dépôt.
- `reel.py <chaîne> hub|natif [build|test]` : les vrais exécutables, contre un build à froid au même endroit dans un dépôt sans voisin : sections, lignes d'`addr2line`, octets.
- `mesure.py <chaîne> <projet> [build|check|test] -v base,froid,magasin,semis -n N -j N` : temps, CPU, instructions, RAM, écritures.

Le script attend ses chaînes dans `tc/`, trois dossiers au-dessus de lui. Un `rustc-wrapper` vide (`CARGO_BUILD_RUSTC_WRAPPER=`) coupe `.rustc_info.json`, donc le semis : utiliser `direct`, qui ne fait rien.
Pourquoi une unité n'est pas reprise : `CARGO_LOG=cargo::compiler::semis=debug`.
