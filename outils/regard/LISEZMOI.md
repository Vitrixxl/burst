# Outils du regard neuf

Écrits pour `~/.cache/rustc-rapide/regard`, où ils cherchent `bench/<projet>`, `tc/<chaîne>` et `cibles/`. Voir [docs/regard.md](../../docs/regard.md).

| Outil | Ce qu'il fait |
|---|---|
| `build.sh` | un build à froid, sous `perf` si `PERF` est donné ; `WRAP=lazy.sh` note chaque crate |
| `charge.py`, `qui.py`, `detail.py`, `compare.py` | profil de tous les processus : par sorte de crate, par étape, entre deux builds |
| `observe.sh`, `listes.py`, `demande.sh` | noter ce que chaque crate demande, en faire la liste, construire avec elle et compter les corps manquants |
| `fin.py`, `chaque.c`, `incr.py` | mesure fine, rustc par rustc : instructions et RAM de chaque crate, à froid ou après une modification |
| `mes.py` | mesures alternées, avec la RAM de pointe |
| `memes.py`, `ecarts.py` | comparer deux programmes fonction par fonction, puis classer les différences |
| `stat.sh`, `direct.py` | compteurs du processeur ; rendre directs les appels par la table GOT |
| `doubles.py` | code produit en double entre crates |
| `tranche/`, `lignes/` | le premier essai : vider les corps dans les sources, d'après les noms ou les lignes restées dans les programmes |
