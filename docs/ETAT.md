# Où en est le travail (30 décembre 2026, 19 h 45)

**÷ 4 est atteint pour le cas le plus courant sur une grosse crate, une ligne de plus. Le reste est entre ÷ 1,4 et ÷ 3.** Rien n'est installé chez l'utilisateur.
Ces mesures sont celles d'une version **non optimisée** ; la chaîne optimisée du même code (`uni-v2`, PGO et BOLT) est en construction.

## En bref
- Tout est sur la branche **`uni`** : `patches/uni.patch`, un seul correctif sur les sources officielles. Les autres séries de `patches/` sont des étapes, gardées pour comprendre.
- `outils/reconstruit.sh <nom>` construit l'état courant, `outils/suites.sh <nom> <ui|inc|cargo|unit>` passe une suite officielle.
- `tc/base` est le rustc de l'utilisateur, celui de sa distribution, sans optimisation par profil. Sur `archlinux`, c'est le rustc officiel, optimisé.

## Mesures (`w5`, contre le rustc de l'utilisateur)
Sur `ows`, les deux chaînes en alternance. Une grosse crate de 106 000 lignes, rustc seul :

| | Temps | CPU | Instructions | RAM |
|---|---|---|---|---|
| à froid | 61,4 → 21,4 s (÷ 2,9) | 90 → 72 s | 481 → 356 G | 3 508 → 3 378 Mo |
| **une ligne de plus** | 16,4 → 4,1 s (**÷ 4,0**) | 18,7 → 7,1 s | 99 → 36 G | 2 526 → 1 182 Mo |
| une constante | 7,9 → 3,8 s (÷ 2,1) | 8,0 → 6,3 s | 41 → 30 G | 1 804 → 1 092 Mo |
| un appel générique de plus | 17,8 → 7,2 s (÷ 2,5) | 26,4 → 17,3 s | 148 → 89 G | 2 752 → 2 077 Mo |
| rien (lignes vides) | 7,2 → 2,7 s (÷ 2,7) | 7,1 → 4,5 s | 37 → 22 G | 1 686 → 803 Mo |
| `check` à froid | 31,7 → 14,3 s (÷ 2,2) | 31 → **37 s** | 167 → 165 G | 2 078 → **2 210 Mo** |
| `check`, une ligne de plus | 9,2 → 3,5 s (÷ 2,6) | 9,2 → 4,9 s | 51 → 25 G | 1 469 → 943 Mo |

`hub`, un projet de nombreuses crates, tous les processus :

| | Temps | CPU | RAM de pointe |
|---|---|---|---|
| build à froid | 33,3 → 20,2 s (÷ 1,6) | 297 → 210 s | 1 648 → 1 701 Mo |
| après une modification | 1,35 → 0,81 s (÷ 1,7) | 2,1 → 0,9 s | 806 → 304 Mo |
| `check` à froid | 19,8 → 13,7 s (÷ 1,4) | 164 → 142 s | 1 496 → 1 451 Mo |
| `check` après une modification | 0,69 → 0,36 s (÷ 1,9) | 1,0 → 0,4 s | 135 → 114 Mo |

- La RAM à froid est celle de `pointe.py` (100 fois par seconde), en moyenne sur 2 ou 3 passages qui varient de 5 à 9 %. `bench.py`, dix fois moins fin, se trompait de 17 %.
- **Le premier build d'un worktree neuf** part de ce que son voisin a compilé : `hub` 49 → 0,24 s, et un gros espace de travail 346 → 5 s, les mêmes exécutables à l'octet près (un passage, machine chargée).

## Ce que fait chaque partie
| Partie | Idée | Où |
|---|---|---|
| Cranelift | génère le code de développement ; une crate qui a besoin de LLVM y retourne dans le même processus | `rapide` |
| Incrémental | graphe et caches complétés au lieu d'être réécrits, positions relatives | [incremental.md](incremental.md) |
| Coupure | une crate dont l'interface n'a pas changé ne fait pas recompiler les autres | [coupure.md](coupure.md) |
| Reliure | un exécutable est relié sans être recompilé quand seules ses dépendances ont changé | `essais/relier` |
| Magasin | un dossier commun des crates de crates.io déjà compilées, macros et scripts compris | `essais/magasin` |
| Semis | le premier build d'un worktree neuf part de son voisin | `essais/semis` |
| Frontal spéculatif | plusieurs fils, les mêmes octets qu'un seul | ci-dessous |
| Chaîne finale | PGO, ThinLTO et BOLT | [pgo.md](pgo.md) |

### Le frontal spéculatif
Avec plusieurs fils, le rustc officiel ne donne pas toujours les mêmes octets, ni les messages dans le même ordre. Ici le fil principal fait **tout, dans le même ordre qu'avec un seul fil**. Des fils d'appoint, les
« aides », exécutent d'avance les requêtes dont il aura besoin. Dès que l'une d'elles va laisser une trace (message, définition, valeur prise à une autre requête), elle abandonne, et le fil principal refait ce travail.

4 fils d'office pour le premier build incrémental d'une crate, et pour la recompilation des grosses (graphe de plus de 32 Mo). `RUSTC_JOBS_FRONTEND=n` force. Ce que font les aides, dans l'ordre :
1. Elles lisent et analysent les fichiers des modules : la session précédente a noté lesquels.
2. Elles abaissent les éléments vers le HIR, en partant de la fin.
3. Elles vérifient les fonctions, puis calculent le code mort et l'ensemble atteignable.
4. Elles encodent les métadonnées « à blanc », de la fin vers le début, en jetant les octets : le fil principal trouve les résultats déjà lus.
5. L'une fait la collecte des fonctions à générer, les autres la précèdent, puis elles génèrent du code.

### Une ligne de plus coûte comme une constante
Restaient trois positions absolues. L'attribut `#[derive]`, ce qu'une macro de la crate ajoute à ses arguments, et les appels faits depuis une macro sont maintenant relatifs à ce qui bouge avec eux. Et le nombre d'instructions
d'une fonction, qui servait à répartir le code, est arrondi. Avant, les deux faisaient refaire la collecte de toute la crate.

## Vérifié
| Essai | Version | Résultat |
|---|---|---|
| `tests/ui` | `w1` | 22 129 passés, 2 échecs connus : un type aligné sur 512 Mo, et `nofile-limit.rs`, dû à mold |
| `tests/incremental`, `codegen-units`, `mir-opt` | `w1` | 636 passés, 1 échec attendu (`function_interfaces.rs`) |
| Suite de Cargo | `w1` | 4 276 passés, 5 échecs connus |
| Essais unitaires de rustc | `w1` | 299 passés, 6 échecs : corrigés ensuite, **pas encore repassés** |
| 1 fil contre 4, 18 259 programmes (`essais/fils/fils.py`) | `w4` | 9 différences, toutes le numéro d'un `allocN` ; corrigées dans `w5`, 0 sur 400 essais ciblés |
| Grosse crate après 6 modifications contre un build à froid (`valide.sh`) | `w1` | 0 unité différente sur 199, métadonnées comprises |
| Code qui bouge (`essais/positions`) | `w4` | 518 modifications, faites puis défaites : 0 différence, débogage compris |
| `coupure.py`, `semis.py` avec magasin | `w4` | 87 sur 87, 61 sur 61 |
| Plantages et blocages (`martele.sh`) | `w4` | 370 constructions à froid : aucun |

**Pas encore fait** : clippy et rustdoc sur de vrais projets, `tests/run-make`, les suites sur la chaîne optimisée.

## Bugs trouvés aujourd'hui dans le frontal spéculatif, tous corrigés
Aucun n'a été installé chez l'utilisateur. Ils disent où regarder la prochaine fois.
- **Blocage** : des aides attendaient sur un verrou en gardant leur jeton de travail, dont une autre avait besoin. Une aide n'attend jamais autrement que par `while_blocked` ou une requête.
- **Attribut collé au mauvais élément** : les attributs en cours de lecture sont gardés par le fil. Une aide qui abandonnait les laissait à l'élément suivant. Tout état propre à un fil doit être remis à zéro quand on abandonne.
- **Mémoire lue après avoir été libérée** : la dernière aide libérait l'analyse des noms, puis y touchait encore.
- **Octets différents d'une fois à l'autre** : les expansions de `?`, `for` et `await` étaient numérotées dans l'ordre des fils.

## Limites connues
- Un script de construction qui lit sans le dire un fichier du projet, ou une macro qui parcourt tout l'environnement, peut donner un résultat périmé au magasin ou au semis.
- Un `.rmeta` incrémental peut garder l'ancienne empreinte d'un fichier source quand seule sa fin a changé. Le rustc officiel fait pareil, plus souvent.
- `check` à froid d'une grosse crate : 18 % de CPU en plus et 6 % de RAM en plus, pour 2,2 fois moins de temps.

## À faire ensuite
1. Mesurer et vérifier `uni-v2`, puis proposer une installation à l'utilisateur.
2. Ce qui reste sur un seul fil dans une recompilation, 1,3 s sur 3,8 : expansion des macros (0,7 s), résolution des noms (0,35 s), parcours de l'arbre (0,25 s). Le profil est plat.
3. À froid, sur `hub` : supprimer du travail entier, aucune crate ne dépasse 4 % du CPU.

## Mesurer et chercher
- `perf-fleet.sh <chaîne> <modif>` puis `frise.py` : ce que fait le fil principal, dixième de seconde par dixième, et si les autres travaillent. `fonctions.py <début> <fin>` détaille un moment. C'est ce qui a trouvé presque tous les gains du jour.
- `abandons.sh <modif>` : pourquoi les aides abandonnent. `essais/fils/ecart.py <chaîne> <programme>` : seulement les lignes de messages qui changent.
- Toujours alterner les deux chaînes : la fréquence du processeur a varié de 20 % dans l'après-midi.

## Écarté
- Nightly 1.103 : refuse `asn1-rs` 0.6.2. Serveur `rustc` persistant : un démarrage ne coûte que 9 ms. `hint-mostly-unused` : aucun gain avec Cranelift.
- Le frontal à plusieurs fils du rustc officiel : la même commande ne donne pas toujours les mêmes octets.
- mimalloc : moins d'instructions, mais plus de RAM. glibc au lieu de jemalloc : 8 % de RAM en moins, 34 % de CPU en plus. Voir [pgo.md](pgo.md).
- Débogage réduit des dépendances, macros optimisées, écriture anticipée des bibliothèques : aucun gain mesuré.
