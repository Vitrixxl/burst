# `cargo build --release` après une modification (31 décembre 2026)

**Sur 38 vrais commits de trois projets, sans LTO : 741 → 387 s d'attente (−48 %), 11 724 → 4 999 G d'instructions (−57 %).** Le programme est, à l'octet près, celui d'un build qui part d'un cache vide. Ce n'est
pas celui du rustc officiel : les crates de l'espace de travail sont découpées autrement (voir plus bas). Branche `release-suite-uni7`, réunie avec `uni7` b8677fb3. Avec LTO, rien ne change.

## Où part le temps
Crate principale de `hub`, une constante changée : 53 s de CPU, dont **50 dans LLVM**, pour 16 unités. Une ou deux seulement changent vraiment.

Le cache des unités écrit pour le LTO sert maintenant à toute crate de l'espace de travail compilée avec optimisation : le premier passage de LLVM est repris si l'IR est la même, le second si le module
est le même une fois importées les fonctions des autres. Tel quel, il ne reprenait presque rien : **une unité changeait pour quatre raisons étrangères à son code**.

| Ce qui changeait pour rien | Remède |
|---|---|
| La somme de contrôle de chaque fichier source, dans le débogage (12 unités sur 14) | une marque à la place ; la vraie valeur est écrite dans l'objet à la fin |
| Les numéros de ligne, du débogage et des paniques : décaler un fichier de 3 lignes refaisait 7 unités sur 16 | numéros relatifs à l'élément, corrigés sur place dans l'objet ; les positions de panique sont des symboles, définis dans un petit objet à part |
| Le découpage : rustc réunit toujours les plus petites unités, donc une fonction de plus peut tout redistribuer | modules rangés par nom et coupés à des endroits stables |
| Le numéro que LLVM donne aux constantes sans nom : une de plus, et toutes les unités qui importent de là changent | un nom tiré de leur contenu |

## Mesures
`workstation2`, 6 fils, basse priorité. Le même rustc avec et sans le cache (`CARGO_MODULE_CACHE=0`) : le gain s'ajoute à ce que `uni7` donnait déjà.

| Vrais commits, l'un après l'autre | Temps | Instructions |
|---|---|---|
| `hub`, 12 commits | 459 → 240 s (**−48 %**) | 7 534 → 3 024 G (−60 %) |
| `just`, 13 commits | 230 → 108 s (**−53 %**) | 3 378 → 1 486 G (−56 %) |
| `ripgrep`, 13 commits | 52 → 40 s (**−23 %**) | 812 → 489 G (−40 %) |

| Une seule modification | Temps | Instructions |
|---|---|---|
| `hub`, une ligne (médiane de 3, alternées) | 24,7 → **9,8 s** | 397 → 82 G |
| `hub`, une constante (médiane de 3, alternées) | 11,6 → **7,1 s** | 175 → 52 G |
| Grosse crate, une ligne (un passage) | 111 → **58 s** | 1 703 → 493 G |

- **À froid** : +0,8 % d'instructions sur `hub` (2 602 contre 2 581 G) et 152 contre 150 s ; `just` 44,4 contre 44,3 s ; `ripgrep` 17,4 contre 17,4 s.
- **RAM** : la crate principale de `hub` demande 736 Mo au lieu de 894 après une ligne, 758 au lieu de 934 après une constante.
- **Disque** : +407 Mo dans le `target` de `hub` (1 567 → 1 974), 190 Mo pour la grosse crate, 114 pour `ripgrep`, 26 pour `just`.
- **Une constante gagne moins en secondes qu'en CPU** : ce qui reste se suit sur un seul fil. Dans la grosse crate, l'unité modifiée passe 20 s au premier passage, 19 au second, 18 à écrire le code machine.
- `ripgrep` gagne moins : ses commits touchent la liste des options, que presque toutes ses unités recopient.
- Les commits de `just` et `ripgrep` et la grosse crate ont été mesurés avant la réunion (`s6`, même découpage), le reste après (`m2`).

## La vitesse des programmes
LLVM intègre toujours une fonction qui n'est appelée qu'une fois dans son unité. Le découpage décide donc de quelques intégrations au hasard, **avec la règle de rustc aussi** : `rg --json` exécute 1,45 G d'instructions
avec 14, 16 ou 20 unités, et 1,70 avec 10, 12, 18 ou 22. Il faut donc plusieurs tirages (nombres d'unités différents) et plusieurs programmes.

**Mon découpage avait en plus un vrai biais, corrigé.** Une fonction `#[inline]` est copiée dans chaque unité qui s'en sert. Deux modules voisins qui l'appellent une fois chacun se retrouvaient dans la même unité, avec une
seule copie pour deux appelants : au-dessus d'un certain coût, LLVM ne l'intègre plus (`StandardStream::write` dans `rg` : coût 1 230, seuil 325). Maintenant, une telle fonction est recopiée pour chacun de ses appelants
avant l'optimisation, jusqu'à quatre, et LLVM décide comme il l'aurait fait pour chaque module seul.

| Instructions exécutées, contre la règle de rustc | Moyenne | Pire cas |
|---|---|---|
| `rg`, 12 travaux, 7 tirages | JSON **−8,4 %**, `--vimgrep` −5,9 %, affichage −4,3 %, le reste de −1,6 à +0,1 % | +0,5 % |
| `just`, 9 travaux, 5 tirages | +0,3 % | +0,7 % |
| 23 crates connues, 16 unités (le réglage par défaut) | −0,8 % | +1,9 % (`petgraph`, à la limite de ce que la mesure distingue) |
| 23 crates connues, 13 et 19 unités | −0,2 et +0,4 % | `similar` +8,9 % à 13, `nom` +19 % à 19 ; `nom` gagne 12 % aux deux autres |

**Ce que la règle coûte** : avec un cache vide, l'espace de travail demande 3,6 % d'instructions de plus sur `ripgrep` et 2,3 % sur `just` que la règle de rustc sans cache, pour le même temps. Après une modification, les 13 commits de
`just` passent de 1 486 à 1 527 G et de 107,5 à 109,5 s.

**Essayé et écarté**
| | Programmes | Pourquoi non |
|---|---|---|
| Seuil d'intégration des fonctions `#[inline]` à 500 ou 800 | `rg` toujours à +3 et +5 % | le coût est de 1 230 ; plus haut, il ralentit d'autres travaux |
| Seuil d'import de ThinLTO à 130 ou 150 au lieu de 100 | supprime un tirage malchanceux (`nom`, +19 % à 19 unités) | +3 à +4 % d'instructions à chaque build, pour un hasard que rustc a aussi |
| Couper un gros module entre ses fonctions, puis ses méthodes | les analyseurs perdent 3 à 7 % | rien de gagné à la compilation |
| 64 unités au lieu de 16 | +2,9 % | |
| **Seuil d'intégration général à 400 au lieu de 250** | **−1,7 %** en moyenne sur les 23 crates, −2,4 à −7,8 % sur `rg` : plus rapide que le rustc officiel | +4 % de taille, +8 à +9 % d'instructions de compilation. Réglage possible, pas retenu : compiler vite passe d'abord |

## Vérifié sur la réunion avec `uni7` fe5911a7 (`m1`, puis `m2`)
| Essai | Résultat |
|---|---|
| Programmes et `.rlib` contre un cache vide, au même endroit, sans LTO : 17 versions de `hub`, `just` et `ripgrep` | 0 octet différent |
| La même chose avec LTO, complet (`hub`, `just`) et `thin` (`ripgrep`) : 14 versions | 0 octet différent |
| `essais/release/positions.py` : crates tirées au hasard où tout panique, 5 réglages de débogage, 10 modifications chacune ; messages, piles d'appels et lignes contre les vraies lignes données à LLVM | 0 écart |
| `essais/release/pannes.py` : 17 programmes (`.loc`, `.file`, `.pushsection .debug_line`, `.debug_info`, `.debug_abbrev`, fonction de 3 000 lignes, fichier généré de 70 000), 3 débogages, 1 et 16 unités, et des échecs forcés | 102 cas contre le rustc officiel, mêmes messages une seule fois et même programme ; 96 vrais détours, 1 998 forcés |
| `tests/ui` | 22 109 passés, 22 échecs : ceux d'`uni7` |
| `tests/ui` avec `-O`, débogage et 4 unités : sans cache, cache vide, cache déjà rempli | 21 991 passés et les mêmes 140 échecs les trois fois ; 17 000 unités faites, 1 500 reprises au dernier passage |
| `tests/incremental`, `codegen-units` | 178 passés et les 2 échecs connus ; 46 sur 46 |
| `juste.sh`, `faux.sh` sans et avec le cache | passent, 160 sur 160 deux fois |
| Suite de Cargo : profils, fraîcheur, LTO, scripts (642 essais) | 639 passés, 3 échecs. Aucun ne touche au cache, mais ils n'ont pas été comparés à `uni7` seule |

- **`tests/incremental` a trouvé un vrai défaut, corrigé** : avec `-O` et `incremental = true`, plus aucune unité n'était reprise.
- `m2` ne diffère de `m1` que par cette correction. `tests/ui`, `tests/incremental`, `codegen-units` et les temps de `hub` sont ceux de `m2` ; le reste a passé sur `m1`.
- **Refait sur la dernière réunion** (`m3`, `uni7` b8677fb3) : 11 versions de `hub` et `ripgrep` sans et avec LTO contre un cache vide, 0 octet différent ; `positions.py`, 21 versions, 0 écart ; un avertissement de
  l'assembleur s'affiche à chaque build ; `tests/ui` 22 109 passés et 22 échecs, `tests/incremental` 178 et 2, les mêmes qu'avant.
- **Pas vérifié** : `tests/run-make`, `tests/debuginfo` et un vrai débogueur ; une autre machine que x86-64 Linux.

## Limites
- **Seulement en x86-64 Linux**, sans LTO ni `incremental = true`. Ailleurs le cache marche, mais les sommes et les lignes salissent les unités comme avant.
- **En CI ou avec `CARGO_MODULE_CACHE=0`, le découpage redevient celui de rustc** : ce n'est pas le même programme que sur la machine de développement.
- Une unité dont LLVM a dit quelque chose n'est jamais reprise, pour que le message revienne à chaque fois.
- **Un objet que notre lecteur de DWARF ne comprend pas n'est pas une erreur** : `asm!` peut ajouter n'importe quoi dans `.debug_line`. Cette unité seule repasse dans LLVM avec les vraies lignes dans son IR, sans refaire le
  frontal ni répéter un message. Elle le refait à chaque build. La raison ne va que dans `RUSTC_MODULE_CACHE_LOG`.

## Ce qui reste, par ordre de secondes gagnées
1. **Une grosse unité sur plusieurs fils.** LLVM sait couper un module après l'optimisation (`SplitModule`) : les intégrations sont faites, la vitesse ne devrait pas bouger. Au plus 14 s sur les 58 de la grosse crate, estimé, pas essayé.
2. **Le graphe de dépendances en `--release`, sans changer le code.** Une modification sans effet coûte encore 4,2 s sur `hub` (34 G) et 27 s sur la grosse crate (271 G) : frontal, IR, clés.
   Avec `incremental = true` (`hub`, 16 unités, `m2`) : 0,9 s et 9 G quand rien ne change, mais 10,3 s et 139 G pour une ligne, 7,5 s et 75 G pour une constante, donc pas mieux que le cache. Le graphe coûte
   1,5 % d'instructions à froid. L'idée est de réunir les deux : le frontal repris par le graphe, le code par le cache.
   Une dizaine d'endroits de rustc changent le code en incrémental ; branche `release-graphe`, écrite, **jamais compilée**.
3. **Une clé plus fine pour le second passage** : dans la grosse crate, 13 unités sont relues entières (0,8 s chacune) pour conclure que rien n'a changé.
