# Où en est le travail (30 décembre 2026, 7 h)

**La cible (÷ 4) n'est pas atteinte, et rien n'est installé chez l'utilisateur.** Mais les quatre branches sont réunies, passent presque toutes les suites officielles, et une
modification dans une grosse crate coûte deux fois moins.

## En bref
- La branche **`tout`** réunit `rapide`, `coupure`, `incremental` et `final`. Dernière chaîne vérifiée : `t4`. `t5` y ajoute les correctifs de Cranelift trouvés par `tests/ui`.
- Les branches se rebasent sur `rapide` puis `tout` se refait : `git reset --hard coupure`, puis `git cherry-pick rapide..incremental rapide..final`. Aucun conflit à ce jour.

| Branche | Contenu | Note |
|---|---|---|
| `rapide` | Cranelift avec LLVM en secours, `check` en pipeline | ce fichier |
| `incremental` | recompilation d'une grosse crate | [incremental.md](incremental.md) |
| `coupure` | ne pas recompiler les crates dépendantes | [coupure.md](coupure.md) |
| `final` | construire le compilateur avec PGO et BOLT | [pgo.md](pgo.md) |

## Mesures
Contre le rustc actuel de l'utilisateur (`tc/base`, sans PGO, allocateur de glibc). **Fiables : instructions et RAM.** Les temps viennent de machines partagées.

**Une grosse crate de 106 000 lignes** (`mesure-fleet.sh`), rustc seul, `t4` :

| Modification | Instructions | RAM |
|---|---|---|
| une constante | 41,1 → 27,1 G (÷ 1,5) | 1807 → 1035 Mo |
| une ligne de plus | 99,4 → 43,3 G (÷ 2,3) | 2514 → 1321 Mo |
| un appel générique de plus | 148,2 → 73,1 G (÷ 2,0) | 2698 → 1703 Mo |
| rien (lignes vides) | 36,8 → 19,4 G (÷ 1,9) | 1685 → 740 Mo |

**Un espace de travail de nombreuses crates** (`hub`), tous les processus, `h5` à un fil (`rapide` seule) :

| Scénario | Temps | Instructions | RAM de pointe |
|---|---|---|---|
| à froid | 95,7 → 51,0 s | 1130 → 838 G | 1367 → **1760 Mo** |
| après une modification | 5,2 → 2,0 s | 23,1 → 17,8 G | 642 → **994 Mo** |
| `check` à froid | 41,3 → 33,1 s | 577 → 546 G | 1040 → **1559 Mo** |
| `check` après une modification | 1,13 → 0,92 s | 5,1 → 5,0 G | 136 → **253 Mo** |

**La RAM de `hub` empire : c'est contraire à la règle, à régler.** Deux causes connues : jemalloc (l'officiel aussi en souffre : 86 Mo contre 70 pour la plus grosse compilation), et plus
de rustc en même temps, puisque le pipeline attend moins. Le reste (99 Mo) n'est pas expliqué.

Le 1.100.1 officiel, optimisé par profil, fait 1,38 fois moins d'instructions que `tc/base` sur `check` : c'est à peu près ce que PGO doit nous apporter en plus.

## Vérifié
| Essai | Chaîne | Résultat |
|---|---|---|
| `juste.sh` (avec LTO), `faux.sh` sans et avec suivi | `t4` | 11 sur 11 ; 160 sur 160 deux fois |
| `coupure.py`, et 4 suites au hasard | `t4` | 87 sur 87 ; 4 sur 4 |
| `valide.sh` : grosse crate après 6 modifications contre un build à froid | `t4` | **0 objet différent sur 229**, messages identiques |
| `tests/ui` | `t4` | 22 073 passés, **58 échecs** (voir plus bas) |
| `tests/incremental`, `codegen-units`, `mir-opt` | `t4` | 636 passés, 1 échec attendu : `function_interfaces.rs` veut qu'une vérification soit refaite, elle ne l'est plus |
| Suite de Cargo | `t4` | 4 027 passés, 208 échecs dus au lancement (dépôt git, Ctrl-C) : en cours de reprise |

Les 58 échecs de `tests/ui`, corrigés dans `t5` (à revérifier) :
- **Deux programmes faux, bugs de Cranelift aussi en amont.** `static B: &T = A;` pointait vers un autre exemplaire que `A` ; un flottant trop grand converti en `i128` donnait 0 quand la fonction de
  libgcc était liée à la place de celle de Rust.
- Une trentaine d'essais d'intrinsèques instables : ces crates passent par LLVM.
- Le reste : une note en trop après une erreur ordinaire, des messages moins précis.

## Ce que la nuit a appris
- **Frontal à 8 fils : retiré.** La même commande ne donne pas toujours les mêmes octets (`pareil.py` ; le 1.100.1 officiel non plus), et la RAM augmente, pour presque aucun temps gagné.
- **Une ligne de plus** refaisait les vérifications des fonctions suivantes : rustc notait leur position absolue pour comparer deux positions, et `?`, `while` et `.await` la mettaient dans leur empreinte.
  `lignes.py` le mesure. Restent les macros définies dans la même crate, et `return`, `while`, `for`, `.await` pour la vérification des types seulement.
- **Un appel de plus** recompilait presque toute la crate : au-delà de 256 unités, la fusion se faisait selon les tailles exactes. Elle se fait maintenant par nom et par ordre de grandeur.
- **Bug trouvé à la relecture** : la table du graphe incrémental ne se vidait jamais, et la recherche aurait fini par ne plus s'arrêter. Corrigé, avec un essai unitaire.
- Un `rmeta` incrémental diffère de celui à froid, avec l'officiel aussi. Les chemins des sources et de la cible finissent dans les fichiers : ne comparer que des builds faits au même endroit.

## À faire, dans l'ordre
1. **`t5`** : `essais.sh`, `juste.sh`, `valide.sh`, puis `complet.sh t5` (toutes les suites officielles, une vingtaine de minutes). Pour chaque échec, comparer avec `RUSTC_DEV_BACKEND=llvm`.
2. **RAM** : essayer l'allocateur de glibc et `dirty_decay_ms`, puis la libération plus tôt dans rustc. Mesurer la pointe d'un seul processus et celle de tous.
3. **PGO, ThinLTO, BOLT** : `final.sh tout-v2 tout`. L'étape instrumentée marche (6 min) ; l'entraînement tournait à 7 h.
4. Mesurer `apps` et `natif`, jamais essayés avec `tout`. Clippy et rustdoc aussi.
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
