# Le travail refait d'une commande à l'autre (31 décembre 2026)

**Partager le frontal entre deux commandes différentes ne vaut pas la peine : même parfait, il enlèverait 9 à 24 % d'un enchaînement courant, jamais 30 %.** En cherchant pourquoi `cfg(test)`
coûte tant, une vraie cause est sortie : une ligne ajoutée au-dessus d'un essai faisait recollecter le code de toute la crate. Corrigé (branche `variantes`).

## Ce que font les vraies commandes
Dans 204 sessions de travail, seulement les sous-commandes : 3 540 `test`, 3 382 `build`, 713 `check`, 607 `clippy`. Ce qui a changé depuis la commande d'avant, d'après le texte des modifications (approché) :

| Depuis la commande précédente | Part |
|---|---|
| la structure : une fonction, un import, un champ, un fichier | 46 % |
| seulement des corps de fonctions | 24 % |
| rien | 28 %, dont 11 points pour une commande *différente* |

## Le plafond du partage, sur la grosse crate
Bibliothèque seule, G d'instructions. L'écart entre une vraie ligne et une ligne vide est tout ce qu'un cache de résultats commun (types, emprunts, MIR, code) peut épargner à la deuxième commande.

| | une ligne | ligne vide | écart |
|---|---|---|---|
| `check` | 23,1 | 18,5 | 4,6 |
| `build` | 26,7 | 20,0 | 6,7 |
| essais (`cfg(test)`) | 42,3 | 30,7 | 11,6 |
| `clippy` | 35,0 | 31,2 | 3,8 |
| avec l'image : `check` | 7,7 | 3,9 | 3,8 |
| avec l'image : `build` | 12,6 | 5,7 | 6,9 |
| avec l'image : essais | 16,9 | 9,9 | 7,0 |

| Piste | Plafond | Verdict |
|---|---|---|
| Résultats partagés entre variantes, `check` puis `build` | 9 % ; 19 % avec l'image | non |
| Résultats partagés, `build` puis essais | 10 à 17 % ; 24 % avec l'image | non |
| Frontal de la bibliothèque repris par ses essais (2,5 s sur 14,9, un fil) | 17 % | non : `cfg(test)` change les macros, les noms et les traits |
| Une image commune à `check` et `build` après un changement de structure | 32 % de la paire | non : cette paire fait 1 % des commandes |
| Premier `test` après le premier `build` : reprendre les résultats de la bibliothèque | estimé à 40 % de la crate, 24 % avec ses dépendances | rare, et le semis couvre déjà les worktrees neufs |
| Dépendances de `clippy` ou `check` prises au `build` | `hub` 327 → 128 G, la grosse crate 499 → 300 G | une fois par dossier ; le magasin le fait déjà d'un projet à l'autre |
| `test --release` après `build --release` (`hub`, une ligne) | jusqu'à 370 G sur 758 : en grande partie le même code, repassé par LLVM | à voir avec le code différé |
| `clippy` après `check` | ses propres vérifications sont refaites en entier : 13 à 18 G par variante | il faudrait rendre ses lints incrémentaux |

**Où va le temps quand rien n'a changé** (un fil) : lecture, macros, noms et HIR font 80 % d'un `check` et 75 % des essais ; types et emprunts, 5 %. C'est ce que l'image évite.

## Une ligne au-dessus d'un essai
Chaque `#[test]` devient une statique qui contient son numéro de ligne. Une ligne ajoutée plus haut dans le fichier change donc la valeur de tous les essais qui suivent, et la collecte
(`collect_and_partition_mono_items`) dépendait de cette valeur entière : elle parcourait et redécoupait toute la crate. Elle n'a besoin que de ce que la valeur *désigne* (fonctions, autres statiques). Une requête à
part, `items_of_static`, ne rend plus que cela. Vingt lignes de rustc.

| Grosse crate, essais | Instructions | Temps | CPU |
|---|---|---|---|
| une ligne de plus, avant | 42,8 G | 6,6 s | 10,1 s |
| une ligne de plus, après | **38,2 G** | 5,6 s | 8,2 s |
| une constante, ou une ligne vide | 34 et 31 G, inchangé | | |

- Vérifié : `essais/variantes/statiques.py`, 168 builds incrémentaux comparés à un build à froid (sorties et symboles), 0 écart, collecte reprise 69 fois ; `tests/incremental` 179 passés et l'échec attendu,
  `codegen-units` 46 sur 46, 2 666 programmes de `tests/ui` sans optimisation, 0 échec ; `juste.sh`, et `faux.sh` 160 sur 160. Pas repassés : tout `tests/ui`, la suite de Cargo.
- Il reste 4,3 G d'écart entre une ligne et une constante, et c'est normal : 3 740 fonctions sont générées de nouveau au lieu de 310, parce que tous les essais placés dessous ont changé de ligne.

### Avec l'image : pas de gain mesuré, et deux choses à regarder
- **Dans `uni7-image` (5bf481a6), l'image garde l'ancien numéro de ligne des essais.** Après une ligne ajoutée, `programme -Zunstable-options --list --format json` donne `start_line` 11 au lieu de 13 : 3 écarts sur 12
  avec `essais/variantes/lignes-essais.py <chaîne> simple`. Un `line!()` déplacé dans la crate cachait le défaut, car l'image renonce alors. La chaîne `ir10` ne l'a plus (0 écart, image utilisée 6 fois sur 12).
- **Avec `ir10`, la grosse crate n'a plus d'image du tout**, ni en `build` ni pour les essais : « a macro has used the kernel, by itself », puis « this crate cannot have an image ». Les essais y coûtent 43 G pour une ligne et 34 G
  pour une constante, comme sans image. Une seule machine (`ows`), un seul passage.
- Sur `uni7-image`, la correction de la collecte ne change rien (16,57 → 16,55 G) : au vu des instructions, la collecte n'y était pas refaite, puisque les lignes des essais n'y changeaient pas. Avec une image juste et qui
  sert, elle devrait compter ; ce n'est pas mesuré.

Autre constat : modifier le corps d'un `#[test]` met l'image hors jeu (« this function cannot be updated »). Vu sur une petite crate seulement.

## Ce que je ferais ensuite
**Que l'image accepte un élément ajouté.** Une seule fonction de plus la met hors jeu : `check` 7,7 → 23,5 G, `build` 12,6 → 29,6 G, essais 16,9 → 41,5 G. Or c'est le cas de deux commandes sur trois après une
modification. C'est le plus gros gain que ces mesures montrent, bien devant tout partage entre commandes.

## Bibliothèques partagées pour les programmes d'essai : arrêté (branche `partage`)
Les dépendances externes et `std` dans une seule bibliothèque partagée, une autre par crate de l'espace de travail, et des programmes d'essai qui s'y réfèrent au lieu de tout contenir.
Écarté au profit du correcteur de programmes liés, qui gagne plus (`cargo test` de `hub` après une modification : 44,2 → 8,4 G) et ne se combine pas avec ceci.

| `hub`, instructions | Avant | Avec |
|---|---|---|
| `test` après une ligne de plus | 52,4 G | 30,2 G |
| `test` juste après `build`, même modification | 40,1 G | 17,6 G |
| premier `test`, après `build` | 203,8 G, dont 36,2 de liens | 193,1 G, dont 22,0 |
| programmes sur le disque | 1 958 Mo | 831 Mo et 446 Mo de bibliothèques |

- **Ce que le correcteur n'a pas** : la place, et le premier lien (un programme d'essai de 160 Mo en fait 1,3 ; 0,15 à 0,5 G au lieu de 1,2 à 2,8). Un programme que la modification ne concerne pas ne passe plus
  par l'éditeur de liens : 0,06 G, rustc compris.
- Grosse crate, `test` après une ligne : 83,2 → 76 à 79 G. L'édition de liens n'y pèse que 17 %.
- **Vérifié** : `essais/partage/pieges.py`, 29 pièges, 0 échec ; les 207 essais de `hub`, mêmes résultats avec et sans.
- **Pas vérifié** : `essais/partage/partage.py` (les 142 cas de `relier.py`) n'a passé qu'un cas ; ni la suite de Cargo, ni `semis`, `magasin`, `coupure`. `CARGO_SHARED_TESTS=all` (les programmes aussi) est écrit, compilé, jamais mesuré.

## Outils (`outils/partage/`)
- `enchaine.py <chaîne> <projet> <étapes…>` : commandes cargo à la suite, chaque rustc et chaque lien comptés à part (`note.c`, `edl`). `E` ajoute une ligne, `C` change une constante, `R` ajoute une ligne vide, `F` une fonction.
- `classe.py` : temps propre par étape, d'après un profil **à un seul fil** ; à plusieurs, les attentes des aides faussent tout.
- `rouge-applique.py` et `lit-rouge.py` : qui fait refaire quoi (trace temporaire à ajouter à rustc). C'est elle qui a trouvé la collecte.
- `habitudes.py` : ce qui précède chaque commande cargo, dans les sessions passées.
