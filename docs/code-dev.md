# Le code de développement aussi rapide que celui de l'officiel (branche `code-dev`, 1er janvier 2027)

Le générateur en une passe compile vite, mais ses programmes étaient plus lents que ceux de l'officiel : ce qu'on gagnait à compiler, `cargo test` le reperdait
à exécuter les essais. Cette branche le corrige sans ralentir la compilation.

## Ce que ça donne
Contre l'officiel, un fil, instructions puis CPU. « Avant » est `uni7`.

| Essais | Avant | Maintenant |
|---|---|---|
| Grosse crate, authentification (stable) | × 1,25 | **× 0,87**, CPU × 0,86 |
| Grosse crate, routes | × 1,02 | **× 0,94**, CPU × 0,92 |
| Grosse crate, création de clés (au hasard : ± 10 %) | × 1,52, CPU × 1,84 | **× 0,66**, CPU × 0,64 |
| `hub`, `coeur` (le cas courant, trois passages sur quatre) | × 1,33 | **× 0,87** |
| `hub`, `series` (sans un essai à durée fixe) | × 1,26 | **× 0,88**, CPU × 1,00 |
| `hub`, `etat` | × 1,42, CPU × 1,24 | × 1,02, CPU × 1,03 |
| `hub`, `vues`, `schema`, `jumeau` | × 1,25 à × 1,29 | **× 0,88 à × 0,92** |
| Petits calculs (`petit.rs`, six programmes) | × 1,18 | **× 0,88** |

Compiler ne coûte pas plus cher, à froid : `hub` 572,1 → 569,1 G ; grosse crate 655,6 → 653,0 G ; ses essais 704,4 → 702,1 G. Programmes 3 % plus petits. RAM 3,08 → 3,05 Go, et 3,81 → 3,77 Go avec ses essais.
La pile aussi rétrécit : 120 000 fonctions en prennent moins qu'avant, 1 200 un peu plus.

**Deux essais ne se comparent pas.** Dans `series`, un essai laisse un programme écrire pendant un temps tiré au hasard, le tue, puis relit tout : un code plus rapide écrit et relit
davantage. C'est l'anomalie « moins d'instructions et pourtant plus de temps ». `coeur` fait 152 ou 120 G chez l'officiel selon le passage, avec le même programme : comparer les cas
semblables, sur quatre passages.

## Les commits, dans l'ordre
| Commit | Petits calculs, cumulé |
|---|---|
| Un dépassement se lit dans les drapeaux : `add` puis `jo`, plus de `setcc`, `xor`, `test` | 1,21 → 1,18 |
| L'adresse d'un élément : décalage ou `lea`, pas `imul` | |
| Comparer et additionner en mémoire, ne pas étendre deux fois, `is_power_of_two` en trois instructions | → 1,17 |
| Pas de cadre de pile quand il ne sert à rien, 128 octets sous la pile quand rien n'est appelé | → 1,14 |
| Moins de copies : un résultat va tout de suite où il sera lu, une case relue vient du registre qui l'a | → 1,12 |
| Les petites fonctions `#[inline(always)]` des dépendances sont fondues, comme chez LLVM | → 1,10 |
| `u128` et `i128` : deux moitiés en registre, multiplication sans appel | `u128` : 1,53 → 1,07 |
| Regarder au-delà d'un saut vers le bloc suivant | → 1,02 |
| SSE2 sur les vecteurs d'entiers | → 1,00 |
| L'adresse d'un élément dans l'instruction elle-même | → 0,99 |
| Une fonction dont le seul `u128` est une constante ; changer de type sans changer de bits : plus envoyées à Cranelift | |
| **Tout ce qui est fait d'un ou deux nombres reste en registre**, et les constantes qui en sont faites sont dans le code | → **0,88** |

Le dernier est le plus gros. La pile rend ce qu'on vient d'y écrire en 4 à 5 cycles : une boucle qui y fait passer son indice attend à chaque tour, sans une
instruction de plus. C'est ce qui donnait autant d'instructions que l'officiel et pourtant un tiers de CPU en plus.

## Ce qui tient debout, à relire en premier
- **Valeur partagée** (`direct/mod.rs`, `folded`) : une lecture n'est pas écrite si l'instruction suivante est la seule à s'en servir ; elle lit en mémoire, ou dans le
  registre d'une autre valeur qui a la même case. Trois conditions : `only_user_of` (c'est bien la suivante qui l'utilise), `can_fold` ou `can_share` (elle ne demande pas de
  registre précis), et le registre est réservé jusque-là (`blocks`).
- **Copies** (`copied`) : un registre dont le contenu est aussi dans une case connue. Tout ce qui écrit un registre (`alloc`, `alloc_for`, `claim`, `define`) ou la mémoire
  (`memory_changes`) l'oublie ; un appel oublie tout (`forget_registers`).
- **Une valeur non écrite** (`leave`) : dans les drapeaux, en mémoire, ou comme morceau d'une adresse, elle n'existe que pour l'instruction suivante. Jamais si un autre bloc la lit
  (`is_global`). Le nombre d'usages restants ne le dit pas : un bloc froid est émis **après** ceux qui relisent ses valeurs, et leurs usages sont déjà décomptés. rustc s'arrête plutôt que de se tromper.
- **Drapeaux** (`flags`) : entre une comparaison et ce qui la lit, il n'y a que des `mov` et des `lea`. Charger zéro est un `mov`, jamais un `xor`.
- **Fonctions fondues** (`inline.rs`) : jamais celles du projet (on doit pouvoir s'y arrêter), rien qui appelle ou panique (il manquerait à une trace).
- **Champ d'une variable en registre** (`part_of_field`) : l'un des deux nombres, d'après sa place, jamais d'après son numéro. Tout désaccord de taille arrête rustc.

## Comment c'est vérifié
- `motifs.py` : fonctions au hasard, une opération à la fois, toutes largeurs, bornes, constantes des deux côtés ; 40 % visent les valeurs partagées (division, décalage par `cl`, multiplication
  longue, appel, panique vue par un `Drop`, opération atomique, écriture à cheval, tous les registres pris). `enveloppes.py` : types d'un ou deux nombres emboîtés au hasard. Les deux
  comparent LLVM, notre générateur et Cranelift seul, vérifient le moteur, et comptent ce qui échappe : 0.
- **`fautes.py` met 30 fautes dans le code, une par une, et les essais les voient toutes.** Il peut aussi **torturer** le générateur sans rien y mettre de faux : blocs rendus froids et mélangés au hasard,
  registres au hasard ou un seul, et tout ce qu'il croit mort écrasé entre deux instructions. Un programme juste doit le rester.
- **Ce que la relecture a trouvé (1er janvier)** : une comparaison perdue après un appel à une fonction `#[cold]`, un programme faux présent depuis le premier générateur et livré dans burst 9. Mes essais
  restaient muets, et ma propre relecture, faite exprès pour chercher cette famille, était passée à côté. Il manquait deux choses : une condition nommée, testée puis relue plus loin, et des blocs
  froids. `blocs.py`, du relecteur, et les quatre autres essais les font maintenant.
- **Un essai qui écrit des programmes invalides ne prouve rien** : `valide.py` les fait accepter par l'officiel, et `fautes.sh` refuse de compter un refus comme une faute vue. C'est arrivé deux fois.
- **Version finale (647fb84f, posée sur `uni8`), 0 écart partout** : `blocs.py` 240 programmes, `motifs.py` 4 320 fonctions, `enveloppes.py` 1 200, `calculs` 140 programmes, `abi` et `melange` 4 800 chacun,
  `simd` 863. Torture : 9 réglages, 63 séries. `tests/ui` sans optimisation 22 107 passés et 24 connus. Corpus `build` et `test` : un seul fichier en plus, `recursion_limit_deref.rs`, que
  `uni-v9` et `uni-v10b` ont aussi dès que le frontal a 6 fils.
- Sur la version d'avant la relecture, mêmes générateurs à deux commits près : `coretests` 3 447 et `alloctests` 2 400 (générateur forcé et vérifié), `tests/ui` avec optimisation 22 109 et 22 connus.
- **Piège** : deux passes de `tests/ui` avec d'autres réglages dans le même dossier se reprennent leurs résultats (22 371 « ignorés » en 8 secondes). Il faut `--force-rerun`.
- `incremental`, `codegen-units` et `mir-opt` 625 passés et 12 connus, `run-make` 400 et 3, les mêmes un par un. Suite de Cargo : 4 094 passés et les 9 échecs connus.
- **Pas fait** : le débogueur à la main sur une fonction sans cadre de pile, au-delà d'un essai.

## Ce qui reste
- Les sauts inutiles d'un bloc à l'autre, les `setcc` relus deux instructions plus loin, les écritures que personne ne relit.
- `u128` × 1,07 : une multiplication vérifiée fait ses quatre produits.
- Les vecteurs de flottants et de 256 bits se font toujours nombre par nombre.
