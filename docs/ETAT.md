# Où en est le travail (30 décembre 2026, 7 h)

**La cible (÷ 4) n'est pas atteinte, et rien n'est installé chez l'utilisateur.** Mais les quatre branches sont réunies, passent presque toutes les suites officielles, et une
modification dans une grosse crate coûte deux fois moins.

## En bref
- La branche **`tout`** réunit `rapide`, `coupure`, `incremental` et `final`. Dernière chaîne vérifiée : **`t5`**, qui passe tout ce qui est ci-dessous.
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
| à froid (`t5`) | 479 → 401 G (÷ 1,2) | 3357 → 3013 Mo |

**Un espace de travail de nombreuses crates** (`hub`), tous les processus. `t4g` = `t4` avec l'allocateur de glibc, celui de `tc/base`, au lieu de jemalloc :

| Scénario | Instructions, `base` → `t4` | RAM de pointe : `base`, `t4`, `t4g` |
|---|---|---|
| à froid | 1130 → 843 G | 1367, 1455 à 1762, 1244 Mo |
| après une modification | 23,1 → 15,5 G | 642, 942 à 1170, 731 Mo |
| `check` à froid | 577 → 550 G | 1040, 1547, 1243 Mo |
| `check` après une modification | 5,1 → 2,4 G | 136, 134, 113 Mo |

- **La pointe de RAM varie beaucoup d'un passage à l'autre** : ne rien conclure d'un seul. Pour `build`, chaque rustc prend moins qu'avant ; c'est leur nombre en même temps qui augmente.
- glibc rend sa mémoire plus tôt que jemalloc, mais coûte 3 à 11 % de cycles sur la grosse crate. **Choix pas encore fait.** `glibc.rs` et `reunit.sh` disent comment refaire `t4g` sans tout reconstruire.
- Temps de `check` après une modification : 1,13 → 0,52 s. Les autres temps viennent de machines trop chargées.

Le 1.100.1 officiel, optimisé par profil, fait 1,38 fois moins d'instructions que `tc/base` sur `check` : c'est à peu près ce que PGO doit nous apporter en plus.

## Vérifié (`t5`)
| Essai | Résultat |
|---|---|
| `juste.sh` (avec LTO), `faux.sh` sans et avec suivi | 11 sur 11 ; 160 sur 160 deux fois |
| `coupure.py`, et 4 suites au hasard | 87 sur 87 ; 4 sur 4 |
| `valide.sh` : grosse crate après 6 modifications contre un build à froid | **0 objet différent sur 229**, messages identiques, deux builds à froid identiques |
| `tests/ui` | 22 129 passés, 2 échecs : un type aligné sur 512 Mo (limite de Cranelift, erreur claire), et `nofile-limit.rs`, dû à mold 3.1.0 (l'officiel plante aussi) |
| `tests/incremental`, `codegen-units`, `mir-opt` | 636 passés, 1 échec attendu : `function_interfaces.rs` veut qu'une vérification soit refaite, elle ne l'est plus |
| Suite de Cargo (`t4`) | tout passe sauf 10 : 3 dus à la machine (git en français, SSL), 3 voulus par la coupure, 4 à l'ordre des messages de `check` en pipeline |
| Essais unitaires de rustc (`t4`) | 138 passés |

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
1. **Choisir l'allocateur** : `alterne.sh` avec `t4`, `t4g`, `g-pad` et `t4-d0` (configs sur `workstation2`), plusieurs passages, machine calme. Cycles et RAM.
2. Finir la suite de Cargo et les essais unitaires sur `t5` (`complet.sh t5`).
3. **PGO, ThinLTO, BOLT** : `final.sh tout-v2 tout`. L'étape instrumentée marche (6 min) et l'entraînement aussi (environ 20 min, refait par groupes : `entraine.py instr pgo <groupe>`). La suite n'a jamais tourné.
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
