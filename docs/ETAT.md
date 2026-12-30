# Où en est le travail (30 décembre 2026, 7 h)

**La cible (÷ 4) n'est pas atteinte : on est entre ÷ 1,6 et ÷ 3 selon le cas, et la RAM monte encore à froid.** Rien n'est installé chez l'utilisateur. La première chaîne complète et optimisée existe
(`tout-v3`).

## En bref
- La branche **`tout`** réunit `rapide`, `coupure`, `incremental` et `final`. Dernière chaîne entièrement vérifiée : **`t5`**. `t6` y ajoute le rendu de la mémoire avant l'édition de liens et l'ordre fixe de Cargo ; elle passe les essais courts et `valide.sh`.
- Les branches se rebasent sur `rapide` puis `tout` se refait : `git reset --hard coupure`, puis `git cherry-pick rapide..incremental rapide..final`. Aucun conflit à ce jour.

| Branche | Contenu | Note |
|---|---|---|
| `rapide` | Cranelift avec LLVM en secours, `check` en pipeline | ce fichier |
| `incremental` | recompilation d'une grosse crate | [incremental.md](incremental.md) |
| `coupure` | ne pas recompiler les crates dépendantes | [coupure.md](coupure.md) |
| `final` | construire le compilateur avec PGO et BOLT | [pgo.md](pgo.md) |

## Mesures de `tout-v3` (PGO, ThinLTO, BOLT)
Contre le rustc actuel de l'utilisateur, sur `workstation` au calme (`autres` de 1 à 5 %), un passage.

| Grosse crate de 106 000 lignes, rustc seul | Instructions | CPU | RAM |
|---|---|---|---|
| à froid | 486 → 299 G (÷ 1,6) | 148 → 80 s | 3405 → 3127 Mo |
| une constante | 41,6 → 21,3 G (÷ 2,0) | 8,8 → 4,6 s | 1811 → 1144 Mo |
| **une ligne de plus** | 100,5 → 33,8 G (**÷ 3,0**) | 22,9 → 7,9 s | 2532 → 1410 Mo |
| un appel générique de plus | 149,8 → 57,5 G (÷ 2,6) | 37,7 → 13,3 s | 2824 → 1805 Mo |
| rien (lignes vides) | 37,0 → 15,2 G (÷ 2,4) | 8,0 → 3,1 s | 1695 → 822 Mo |

| `hub`, tous les processus | Temps | CPU | Instructions | RAM de pointe |
|---|---|---|---|---|
| à froid | 71,6 → 38,4 s (÷ 1,9) | 575 → 278 s | 1130 → 633 G | 1374 → **1625 Mo** |
| `check` à froid | 36,6 → 20,6 s (÷ 1,8) | 303 → 186 s | 577 → 404 G | 1072 → **1542 Mo** |
| `check` après une modification | 0,94 → 0,40 s (÷ 2,4) | 1,4 → 0,4 s | 5,1 → 1,9 G | 122 → 128 Mo |
| après une modification | faussé par le disque | 3,2 → 1,9 s | 23,2 → 14,0 G | 937 → 732 Mo |

## Mesures des chaînes non optimisées
Contre le rustc actuel de l'utilisateur (`tc/base`, sans PGO, allocateur de glibc). **Fiables : instructions et RAM.** Les temps viennent de machines partagées.

**Une grosse crate de 106 000 lignes** (`mesure-fleet.sh`), rustc seul, `t4` :

| Modification | Instructions | RAM |
|---|---|---|
| une constante | 41,1 → 27,1 G (÷ 1,5) | 1807 → 1035 Mo |
| une ligne de plus | 99,4 → 43,3 G (÷ 2,3) | 2514 → 1321 Mo |
| un appel générique de plus | 148,2 → 73,1 G (÷ 2,0) | 2698 → 1703 Mo |
| rien (lignes vides) | 36,8 → 19,4 G (÷ 1,9) | 1685 → 740 Mo |
| à froid (`t5`) | 479 → 401 G (÷ 1,2) | 3357 → 3013 Mo |

**Un espace de travail de nombreuses crates** (`hub`), tous les processus. `t4g` = `t4` avec l'allocateur de glibc, celui de `tc/base`, au lieu de jemalloc :

| Scénario | Instructions, `base` → `t4` | RAM de pointe : `base`, `t4`, `t4g` |
|---|---|---|
| à froid | 1130 → 843 G | 1367, 1455 à 1762, 1244 Mo |
| après une modification | 23,1 → 15,5 G | 642, 942 à 1170, 731 Mo |
| `check` à froid | 577 → 550 G | 1040, 1547, 1243 Mo |
| `check` après une modification | 5,1 → 2,4 G | 136, 134, 113 Mo |

- **Ces pointes de RAM sont fausses pour les builds courts** : `bench.py` regarde 10 fois par seconde. Avec `pointe.py` (100 fois par seconde, médiane de 3 modifications), après une modification :
  **797 → 550 Mo** (`base` → `t6`). La pointe vient surtout de `ld.mold` ; nos rustc y prennent 16 à 22 Mo chacun, contre 34.
- `check` à froid, même méthode : 1414 → 1569 Mo (+11 %), parce que 20 rustc tournent en même temps au lieu de 17, pour des tailles comparables. `build` à froid : à refaire avec `pointe.py`.
- **Allocateur : jemalloc gardé.** À froid sur `hub`, contre jemalloc par défaut : glibc, −8 % de RAM mais **+34 % de CPU** et +23 % de temps ; jemalloc avec `dirty_decay_ms:0`, +52 % de CPU ;
  glibc avec de gros tampons, +42 %. Un passage chacun, l'un après l'autre. `outils/glibc.rs` dit comment refaire la comparaison sans tout reconstruire.
- À la place, `t6` rend la mémoire libérée une seule fois, juste avant d'attendre l'éditeur de liens (`RELEASE_FREED_MEMORY`).
- Temps de `check` après une modification : 1,13 → 0,52 s. Les autres temps viennent de machines trop chargées.

**Un second espace de travail** (`apps`), jamais essayé avant, `base` → `t6`, un passage :

| Scénario | Temps | Instructions | RAM de pointe |
|---|---|---|---|
| à froid | 173,6 → 128,1 s | 4407 → 3195 G | 5022 → 4049 Mo |
| après une modification | 1,10 → 0,85 s | 4,7 → 3,1 G | 299 → 242 Mo |
| `check` à froid | 73,4 → 61,3 s | 1731 → 1437 G | 2525 → 2285 Mo |
| `check` après une modification | 0,49 → 0,42 s | 1,0 → 1,1 G | 120 → 116 Mo |

Le 1.100.1 officiel, optimisé par profil, fait 1,38 fois moins d'instructions que `tc/base` sur `check` : c'est à peu près ce que PGO doit nous apporter en plus.

## Vérifié sur la chaîne optimisée (`tout-v3`, PGO et BOLT compris)
| Essai | Résultat |
|---|---|
| `juste.sh` (Cranelift, puis LLVM), `faux.sh` sans et avec suivi | 11 sur 11 deux fois ; 160 sur 160 deux fois |
| `coupure.py`, et 4 suites au hasard | 87 sur 87 ; 4 sur 4 |
| `valide.sh` : grosse crate après 6 modifications contre un build à froid | 0 objet différent sur 229 |
| `tests/ui` (`ui-final.sh`) | 22 129 passés, 2 échecs : le type aligné sur 512 Mo, et `E0152`, où l'essai ne reconnaît pas le dossier de la chaîne |
| `tests/incremental`, `codegen-units`, `mir-opt` | 179, 46 et 411 passés, 1 échec attendu (`function_interfaces.rs`) |
| Pas passés sur ce binaire | la suite de Cargo (passée sur `t6`, même code), clippy et rustdoc sur de vrais projets |

`ui-final.sh` lance les suites avec un compilateur figé, et `lit-uif.py` en fait le bilan. Il faut les sources de la std dans la chaîne (`lib/rustlib/src/rust`), sinon 526 essais de messages échouent.

## Vérifié sur la version non optimisée (`t5`)
| Essai | Résultat |
|---|---|
| `juste.sh` (avec LTO), `faux.sh` sans et avec suivi | 11 sur 11 ; 160 sur 160 deux fois |
| `coupure.py`, et 4 suites au hasard | 87 sur 87 ; 4 sur 4 |
| `valide.sh` : grosse crate après 6 modifications contre un build à froid | **0 objet différent sur 229**, messages identiques, deux builds à froid identiques |
| `tests/ui` | 22 129 passés, 2 échecs : un type aligné sur 512 Mo (limite de Cranelift, erreur claire), et `nofile-limit.rs`, dû à mold 3.1.0 (l'officiel plante aussi) |
| `tests/incremental`, `codegen-units`, `mir-opt` | 636 passés, 1 échec attendu : `function_interfaces.rs` veut qu'une vérification soit refaite, elle ne l'est plus |
| Suite de Cargo | 4 223 passés, 12 échecs : 3 dus à la machine (git en français, SSL), 3 voulus par la coupure, 4 à l'ordre des messages de `check` en pipeline, 2 à l'ordre des crates de même priorité, tiré au hasard (fixe dans `t6`, où il reste les 10 autres) |
| Essais unitaires de rustc | 138 passés |

`tests/ui` avait trouvé dans `t4` **deux programmes faux, bugs de Cranelift présents aussi en amont**, corrigés dans `t5` : `static B: &T = A;` pointait vers un autre exemplaire que `A` ; un flottant trop grand
converti en `i128` donnait 0 quand la fonction de libgcc était liée à la place de celle de Rust.

## Ce que la nuit a appris
- **Frontal à 8 fils : retiré.** La même commande ne donne pas toujours les mêmes octets (`pareil.py` ; le 1.100.1 officiel non plus), et la RAM augmente, pour presque aucun temps gagné.
- **Une ligne de plus** refaisait les vérifications des fonctions suivantes : rustc notait leur position absolue pour comparer deux positions, et `?`, `while` et `.await` la mettaient dans leur empreinte.
  `lignes.py` le mesure. Restent les macros définies dans la même crate, et `return`, `while`, `for`, `.await` pour la vérification des types seulement.
- **Un appel de plus** recompilait presque toute la crate : au-delà de 256 unités, la fusion se faisait selon les tailles exactes. Elle se fait maintenant par nom et par ordre de grandeur.
- **Bug trouvé à la relecture** : la table du graphe incrémental ne se vidait jamais, et la recherche aurait fini par ne plus s'arrêter. Corrigé, avec un essai unitaire.
- Un `rmeta` incrémental diffère de celui à froid, avec l'officiel aussi. Les chemins des sources et de la cible finissent dans les fichiers : ne comparer que des builds faits au même endroit.

## À faire, dans l'ordre
1. **La RAM à froid** : +18 % en `build`, +44 % en `check` sur `hub`. Chaque rustc prend moins ou autant ; il y en a plus en même temps. Piste : que Cargo tienne compte de la mémoire avant d'en lancer un de plus.
   Durées de `final.sh` : instrumentation 6 min, entraînement 20, rustc et outils 10 à 21, std 2, BOLT 10. BOLT par instrumentation demande plus de 16 Go :
   il échantillonne donc un entraînement normal avec `perf` et les compteurs de branches (processeur Intel).
2. Refaire l'entraînement quand le code ne bouge plus : une dizaine de fonctions modifiées depuis n'ont plus de profil, dont `Span::prepare_to_combine`, très chaude.
3. Regarder la RAM de `--release` sur `hub` : 1800 → 2121 Mo, pour 179 → 137 s et −23 % d'instructions (un passage ; le gain vient sans doute du LLVM officiel, déjà optimisé).
4. `natif` (`t6`, après une modification) : 25,4 → 22,4 G et 629 → 587 Mo en `build` ; 3,6 → 3,3 G et 249 → 215 Mo en `check`. Jamais mesuré à froid.
5. Ce qui reste dans « une ligne » : HIR refait en entier (77 000 éléments), expansion des macros, métadonnées, 4 300 fonctions regénérées pour leurs numéros de ligne.
6. Informations de débogage réduites pour les dépendances ; `-Zshare-generics=no`.
7. Seulement ensuite, proposer une installation : clippy, rustfmt, rustdoc et les std musl et i686 du paquet actuel doivent y être.

## Construire et vérifier
Dans `~/.cache/rustc-rapide` (préparé par machine, voir `LOCAL.md`) : `suite.sh <journal> <nom> <fils>` construit, fige dans `tc/<nom>` et passe `juste.sh` et `faux.sh`. `essais.sh <nom>` fait le reste des
essais courts, ensemble. Ne jamais refaire `tc/<nom>` pendant qu'il sert. Une construction complète prend 4 à 8 minutes, jusqu'à 700 Mo de RAM par fil, 2 Go avec l'instrumentation de PGO.

## Écarté
- Nightly 1.103 : refuse `asn1-rs` 0.6.2. Serveur `rustc` persistant : un démarrage ne coûte que 9 ms. `hint-mostly-unused` : aucun gain avec Cranelift.
- Paralléliser la traduction AST → HIR : elle crée des définitions, dont l'ordre doit rester le même d'un build à l'autre. Frontal à plusieurs fils : voir plus haut.
- mimalloc : moins d'instructions, mais plus de RAM. Voir [pgo.md](pgo.md).
