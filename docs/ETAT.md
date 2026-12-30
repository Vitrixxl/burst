# Où en est le travail (30 décembre 2026, 13 h 40)

**La cible (÷ 4) n'est pas atteinte : on est entre ÷ 1,6 et ÷ 3 selon le cas, et la RAM monte encore à froid.** Rien n'est installé chez l'utilisateur. La première chaîne complète et optimisée existe
(`tout-v3`).

## En bref
- La branche **`tout`** réunit `rapide`, `coupure`, `incremental` et `final`. Dernière chaîne passée par toutes les suites officielles : **`t5`** (`t6` pour Cargo). La plus récente est **`t10`** : tous les essais
  courts passent (`juste.sh` avec LTO et fonctions variadiques, 160 erreurs sur 160 deux fois, coupure 87 sur 87, hasard 4 sur 4), les suites officielles sont à repasser.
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

**Une grosse crate de 106 000 lignes** (`mesure-fleet.sh`), rustc seul, `t10` (RAM : `t4`) :

| Modification | Instructions | RAM |
|---|---|---|
| une constante | 41,1 → 27,1 G (÷ 1,5) | 1807 → 1035 Mo |
| une ligne de plus | 99,4 → 41,4 G (÷ 2,4) | 2514 → 1321 Mo |
| un appel générique de plus | 148,2 → 71,6 G (÷ 2,1) | 2698 → 1703 Mo |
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
  `lignes.py` le mesure. `t9` et `t10` règlent aussi `return`, `while`, `for`, `.await` et les `derive`. Restent les macros définies dans la même
  crate. Le gain est petit (43,3 → 41,4 G) : ce qui coûte n'est plus là, voir « À faire ensuite ».
- **Un appel de plus** recompilait presque toute la crate : au-delà de 256 unités, la fusion se faisait selon les tailles exactes. Elle se fait maintenant par nom et par ordre de grandeur.
- **Bug trouvé à la relecture** : la table du graphe incrémental ne se vidait jamais, et la recherche aurait fini par ne plus s'arrêter. Corrigé, avec un essai unitaire.
- Un `rmeta` incrémental diffère de celui à froid, avec l'officiel aussi. Les chemins des sources et de la cible finissent dans les fichiers : ne comparer que des builds faits au même endroit.

## Trouvé le 30 décembre, en journée (`t13`, puis `uni`)
- **Traits, défaut du rustc officiel** : pour un type fait de beaucoup d'autres (axum, tower), une preuve « vraie aux durées de vie près » était jetée et redéroulée à la main, 1 ms au lieu d'une lecture du cache. Sur la grosse
  crate, la collecte passe de 16,6 à 8 s, et les 229 unités générées sont identiques.
- **Mémoire du processeur** : retrouver un type déjà construit coûtait un quart du typage, en ratés de cache. Un petit cache passe devant la table. À froid, `t11` → `t13` : 272 → 218 G de cycles.
- **Lectures d'une requête, défaut du rustc officiel** : chaque enregistreur portait un octet par nœud du graphe, 8 Mo ici. Remplacé par une petite table.
- **Attributs** : tout élément portant un attribut avec arguments était refait dès qu'une ligne bougeait au-dessus, comme les `derive` d'une structure avec `#[serde(...)]`. Une ligne de plus : 41,4 → 37,6 G.
- `t13` passe tous les essais courts et `valide.sh` (0 unité différente sur 229).

### Le frontal spéculatif
Avec plusieurs fils, le rustc officiel ne donne pas toujours les mêmes octets, ni les messages dans le même ordre. Ici le fil principal fait **tout, dans le même ordre qu'avec un seul fil**, et des fils d'appoint exécutent
d'avance les requêtes dont il aura besoin. Dès que l'un d'eux va laisser une trace (message, définition, valeur prise à une autre requête), il abandonne, et le fil principal refait ce travail à son tour.
`RUSTC_JOBS_FRONTEND=4` l'active. Tout est dans `rustc_data_structures/src/sync/speculation.rs`.

| Grosse crate à froid, sur `archlinux` au calme | Temps | CPU | RAM |
|---|---|---|---|
| rustc officiel, **optimisé** par profil | 48,2 s | 69 s | 3 297 Mo |
| le nôtre, pas encore optimisé, 1 fil | 49,6 s | 62 s | 2 958 Mo |
| le nôtre, pas encore optimisé, 4 fils | **24,5 s** | 84 s | 3 447 Mo |

Vérifié sur `u3` : `essais/fils/fils.py` compile 20 000 programmes de `tests/ui` avec 1 puis 4 fils et exige la même sortie exacte. 18 254 identiques, 7 différents, corrigés depuis sauf un : le numéro des
`allocN` dans le texte de rares erreurs `E0080`. Et `valide.sh` avec 4 fils : la grosse crate après 6 modifications redonne le build à froid, octet pour octet.
8 fils n'apportent rien de plus que 4.

### Les chantiers réunis (branche `uni`)
`uni` = `tout` + `relier` + `magasin` + frontal spéculatif. `semis` finit ses essais.
- **`relier`** : après une modification sur `hub`, 1,73 → 1,41 s et 2,4 → 1,1 s de CPU contre `t6`. A trouvé et corrigé un **programme faux** qui était dans `t6` : une macro réexportée dont seule une dépendance changeait.
- **`magasin`** : dossier neuf, contre le rustc officiel optimisé avec sccache plein : `hub` 20,1 → 11,1 s, `natif` 58,2 → 18,1 s.
- **Une relecture indépendante** a trouvé quatre cas où le magasin pouvait donner un programme faux sans rien dire, et une perte dans le graphe incrémental avec plusieurs fils. Le second est corrigé, les premiers sont en cours.
- **Attention aux références** : `tc/base` est le rustc de l'utilisateur, compilé sans optimisation, sauf sur `archlinux`, où c'est le rustc officiel optimisé.

## Où part le temps, avec la chaîne optimisée (30 décembre, matin)
- **Un cycle « je modifie, `cargo build` » sur `hub`** (`cycle.py`, 2,05 s) : 0,59 s avant le premier rustc, 0,51 s pour la crate modifiée, 0,4 à 0,8 s pour quatre exécutables refaits alors que leur
  code n'a pas changé.
- **Un dossier neuf avec sccache déjà plein** (`tc/base`, scénario `wt`) : 40 s et 181 s de CPU. sccache ne garde ni les macros, ni les scripts de construction, ni les éditions de liens.
- À froid, le profil est plat : aucune crate ne dépasse 4 % du CPU, l'expansion des macros en prend 8 %. Pour aller plus loin, il faut supprimer du travail entier, pas l'accélérer.

## Chantiers en cours (branches parties de `tout`)
| Branche | But |
|---|---|
| `relier` | relier un exécutable sans le recompiler quand seules ses dépendances ont changé |
| `magasin` | un dossier commun, dans Cargo, des crates de crates.io déjà compilées, macros et scripts compris |
| `semis` | le premier build d'un worktree neuf part de ce qu'un worktree voisin a compilé, crates du projet et cache incrémental compris |

Dans `rapide` depuis `t6` :
- Cranelift appelle les fonctions C à arguments variables quand elles ne reçoivent que des entiers et des pointeurs : `open` et `fcntl` envoyaient `tokio`, `rustls` ou `jiff` à LLVM.
- Cargo ne lance pas une crate de plus s'il reste moins de 600 Mo, plus 250 Mo par crate en cours (`memoire.sh` le vérifie avec un faux `/proc/meminfo`).

Écarté, après mesure à froid sur `hub` : débogage réduit des dépendances (−1 % d'instructions, −4 % sans aucun débogage) ; macros optimisées (`build-override.opt-level=2`, CPU × 2,8) ; pousser les
bibliothèques sur le disque dès qu'elles sont écrites (en ext4, les derniers exécutables attendent parfois 5 s des pages que le noyau est en train d'écrire, mais pas à chaque fois, et jamais en btrfs).

## À faire ensuite
1. Réunir les trois chantiers, puis refaire l'entraînement et `final.sh` (une dizaine de fonctions modifiées n'ont plus de profil, dont `Span::prepare_to_combine`, très chaude).
2. Ce qui reste dans « une ligne » sur une grosse crate, `t10`, écart avec « une constante » (14 G) : attente de la génération de code (4 300 fonctions refaites pour leurs numéros de ligne, contre 312), découpage
   en unités (+0,3 s) et collecte (+0,3 s) refaits en entier, 139 vérifications de types. Dans les deux cas : HIR (77 000 éléments, 0,9 s), expansion (0,7 s), résolution des noms (0,4 s).
3. Clippy et rustdoc sur de vrais projets, suite de Cargo sur la chaîne optimisée.
4. Proposer une installation à l'utilisateur.

## Construire et vérifier
Dans `~/.cache/rustc-rapide` (préparé par machine, voir `LOCAL.md`) : `suite.sh <journal> <nom> <fils>` construit, fige dans `tc/<nom>` et passe `juste.sh` et `faux.sh`. `essais.sh <nom>` fait le reste des
essais courts, ensemble. Ne jamais refaire `tc/<nom>` pendant qu'il sert. Une construction complète prend 4 à 8 minutes, jusqu'à 700 Mo de RAM par fil, 2 Go avec l'instrumentation de PGO.

## Écarté
- Nightly 1.103 : refuse `asn1-rs` 0.6.2. Serveur `rustc` persistant : un démarrage ne coûte que 9 ms. `hint-mostly-unused` : aucun gain avec Cranelift.
- Paralléliser la traduction AST → HIR : elle crée des définitions, dont l'ordre doit rester le même d'un build à l'autre. Frontal à plusieurs fils : voir plus haut.
- mimalloc : moins d'instructions, mais plus de RAM. Voir [pgo.md](pgo.md).
