# Le graphe de dépendances en `--release`, sans changer le programme (1er janvier 2027)

> **À la réunion : `Cargo.lock` change.** Il n'était pas suivi par git dans les branches de travail ; `release-graphe2` l'ajoute, avec `src/tools/tidy/src/deps.rs`. Deux ajouts et rien d'autre :
> - dans `[[package]] name = "rustc_data_structures"`, la ligne ` "snap",` entre ` "smallvec",` et ` "tempfile",` ;
> - entre `smallvec` et `socket2`, le paquet :
>   ```toml
>   [[package]]
>   name = "snap"
>   version = "1.1.1"
>   source = "registry+https://github.com/rust-lang/crates.io-index"
>   checksum = "1b6b67fb9a61334225b5b790716f609cd58395f895b3fe8b328786812a40bc3b"
>   ```
>
> `vendor/snap-1.1.1` est déjà dans les sources officielles (il sert à `rustc-perf`), licence BSD-3-Clause, et `"snap"` entre dans `PERMITTED_RUSTC_DEPENDENCIES`.

**Après une modification, le frontal ne refait plus que ce qui a changé** : une ligne dans une fonction coûte 2,0 s au lieu de 3,6 sur `hub`, 0,84 au lieu de 2,0 sur `just`, 13 au lieu de 24 sur la grosse crate. C'est en plus du
[cache des unités](unites.md). Le programme est, à l'octet près, celui d'un build qui part de rien. En marche par défaut ; `CARGO_RELEASE_GRAPH=0` le coupe. Branche `release-graphe2`, pas encore réunie.

## Comment
Le cache évite LLVM, pas ce qui vient avant : tout le frontal, l'IR de toutes les unités et leurs clés étaient refaits à chaque build. Le graphe des builds de développement sait déjà ce qui n'a pas changé. Il sert maintenant
aussi en `--release`, **sans changer le programme** : `incremental = true` change le découpage, les intégrations entre crates et l'import de ThinLTO ; ici, tous ces choix restent ceux d'un build normal (`Options::makes_incremental_code`).

- **Une unité que le graphe dit inchangée n'est pas générée du tout** : son module optimisé vient du cache. Un petit fichier à côté du graphe dit sa clé, les positions de panique et les crates dont elle a besoin.
- **Déplacer du code ne refait rien.** Une unité ne dépend pas de l'endroit où sont ses fonctions, puisqu'elle n'a que des lignes relatives ; elle dépend de leur texte (`lines_of_item`). Une vraie ligne dans un module, hors de tout
  élément, le fait refaire à chaque build.
- **Tout ce qui n'est pas dans le graphe est vérifié à part** : autre rustc de même numéro, marques activées ou non, module effacé du cache, position introuvable. L'unité est alors générée comme d'habitude.
- Seulement là où le cache sert déjà : crates de l'espace de travail, optimisées, sans LTO, hors CI.
- **Pas pour une bibliothèque partagée Rust** (`dylib`, macro procédurale) : ses métadonnées sont dans le fichier livré, et leurs octets dépendent des morceaux repris du build d'avant. Leur contenu relu est le même, mais le fichier ne le
  serait pas. Une `.rlib` est dans le même cas, comme en debug depuis la reprise des métadonnées ; ce qui va dans un programme, lui, est identique.

**Deux commandes dans le même dossier.** `build --release` et `test --release` ne se partagent rien : Cargo donne à chacune son dossier (`modules-lib-x`, `modules-test-lib-x`), avec ses modules et son graphe. Passer de l'une à l'autre ne recompile
rien, et une modification coûte une fois à chacune. Ce que les deux compilent pareil, une bibliothèque liée à des essais d'intégration, est la même unité, faite une seule fois. Deux Cargo en même temps s'attendent,
comme toujours. Si quelqu'un donne à la main le même `RUSTC_MODULE_CACHE` à deux commandes, rien de faux n'en sort : chacune efface les modules de l'autre à la fin, et le graphe qui ne retrouve pas un module le fait refaire.

**La place.** Modules, objets, graphe et résultats du frontal sont compressés par `snap`, en blocs de 1 Mo que plusieurs fils traitent à la fois ; chaque fil en plus demande un jeton au jobserver, sans jamais attendre. Le `zstd`
de LLVM ferait un quart de moins, mais celui que Rust distribue est compilé sans optimisation : 30 instructions par octet relu contre 3, et 120 contre 9 pour compresser. Le graphe ne contient aucun module. Un fichier que rien
n'a changé passe d'une session à l'autre par un lien dur, sans être recompressé.

**Un fichier abîmé est un fichier absent.** Chaque bloc a une somme, l'en-tête aussi, y compris pour les petits fichiers. Sans elle, un seul bit changé donnait un programme différent sans erreur, ou un plantage : 6 fois sur 80. Restent
sans somme le `.rmeta` et la liste des sources, qui n'est qu'une indication.

**Une limite pour tous les graphes**, comme pour l'image : 10 Go (`RUSTC_GRAPH_MAX`, en Mo), 10 Go laissés libres sur le disque (`RUSTC_GRAPH_FREE`), et un graphe oublié 14 jours est effacé. Les plus anciens partent d'abord, jamais
celui qu'un rustc utilise. Une crate sans son graphe est compilée comme avant, avec ses modules toujours dans le cache. `~/.cache/rustc-graphs` ne contient que des liens.

**Jamais une erreur à cause de lui.** Personne n'a demandé ce graphe : s'il ne peut pas être lu, écrit ou verrouillé, rustc compile sans lui et ne dit rien. Cargo ne l'active pas s'il reste moins de 5 Go sur le disque. Deux rustc en même temps dans
le même dossier, par exemple deux Cargo qui partagent un `target` sans verrou commun, peuvent se reprendre des fichiers : ils refont ce qui manque.

## Mesures
`ows` au calme, 6 tâches, médianes de 3 (de 2 pour la grosse crate), versions alternées, `g16` : tout y est sauf les sommes et les jetons. Cache des unités seul → cache et graphe.

| Après une modification | `just` | `hub` | Grosse crate |
|---|---|---|---|
| Rien de vrai changé | 1,84 → **0,50 s** | 1,85 → **0,49 s** | 16,9 → **3,1 s** |
| Une ligne dans une fonction | 2,03 → **0,84 s** | 3,55 → **2,00 s** | 23,9 → **13,2 s** |
| Une constante | 1,96 → **0,83 s** | 2,47 → **1,62 s** | 23,4 → **12,5 s** |
| Instructions, une ligne | 29,7 → 6,4 G | 76,7 → 32,8 G | 430 → 193 G |
| RAM de la plus grosse crate, une ligne | 716 → 422 Mo | 702 → 455 Mo | 3 726 → 2 540 Mo |

**Ce que ça coûte**
- **À froid**, un passage : `just` 9,9 → 10,8 s (+2,2 % d'instructions), `hub` 32,6 → 34,0 s (+3,1 %). La grosse crate, mesurée sur `g8` sans compression : 85,4 → 90,6 s (+3,0 %). RAM de la plus grosse crate : +3 % sur `just`, +8 % sur `hub`.
- **Disque**, cache compressé seul → avec le graphe : `just` 11 → 67 Mo, `hub` 156 → 451, grosse crate 99 → 590. Avant la compression, le cache seul prenait 24, 417 et 192 Mo.

## Vérifié
### La version réunie avec burst 11 (`g31`, branche `release-graphe-11`, 1er janvier 2027 au soir)
| Essai | Résultat |
|---|---|
| `tests/ui` avec `-O` à travers le graphe, deux passages ; au second, chaque résultat repris est recalculé et comparé | 21 996 passés, 135 échecs, tous connus ; 13 708 unités reprises |
| `corpus.py --mode release-graphe` : chaque fichier comme Cargo le compile, deux fois | 20 366 fichiers, 4 différences de plus que `c42`, aucune due à un défaut du graphe : un cycle et un ordre connus, deux lignes brutes de LLVM qui disparaissent avec ou sans graphe |
| `historique.py`, grosse crate, modifications au hasard | 5 étapes, 413 unités reprises, 0 écart |
| `g-perdus.py` : chaque fichier d'une session effacé, coupé ou abîmé, puis une dépendance qui change | moitié des cas : 328 en debug et 430 en `--release`, 0 programme faux, 0 échec |
| `g-reglages.py`, `g-modules.py` : nombre d'unités changé, dossier du graphe impossible à faire, une crate qui passe d'une unité à plusieurs | 0 écart |
| Relecture neuve : gestes au hasard, et ses essais visés des cinq défauts | 0 écart, sauf un essai qui coupait le fichier livré par son lien dur |

Sur la version juste avant la réunion (`g29`) : 967 compilations par `g-blocage.py` sans un blocage, 60 bits changés, 12 tours de conflits, 216 colonnes, 80 fichiers perdus avec avertissement : 0 écart.

**Ce que la relecture a trouvé, corrigé** : un programme périmé sans message quand `interface-uses` manquait (en debug aussi, dans burst 9 et 10) ; une session ne sert maintenant que si tous ses fichiers sont là. Le nombre d'unités demandé
n'était pas suivi. Un build échouait si le dossier du graphe ne pouvait pas être fait. Les lignes du `main` de `cargo test`, et deux éléments au même endroit du source.

**Limites** : un bit changé dans `metadata.rmeta` n'est pas vu, seule sa taille est vérifiée. Une macro d'assembleur qui fabrique le nom `.incbin` en deux morceaux rend l'ancien contenu : c'est le cache des unités, pas le graphe.

### Avant la réunion
Versions : `g18`, puis `g19` qui n'y ajoute que le graphe jamais sans ses résultats, puis `g20`, réunie avec `uni7` 2e975384. Toute la série est repassée sur `g20`, en plus court, sans écart, sauf les fichiers abîmés (`g19`).

| Essai (`outils/release`, `essais/release`) | Résultat |
|---|---|
| `historique.py` : commits dans le désordre, builds tués net, réglages changés puis remis, `test --release` et `check` au milieu, morceaux du cache effacés. Chaque programme et chaque `.rlib` contre un build sans graphe et au cache vide | `g18` : `ripgrep` 12 étapes, `hub` 5 ; `g19` : `just` 10, grosse crate 8 avec des modifications tirées au hasard : 312 fichiers comparés, 0 différence à l'octet près. `g20` : 19 étapes de plus sur les trois premiers, 240 fichiers, 0 différence |
| `positions.py` : lignes, colonnes et piles de panique contre les vraies lignes données à LLVM, normal et avec des détours forcés | 48 versions, 0 écart |
| `pannes.py` : 17 programmes, 3 débogages, échecs forcés, contre le rustc officiel | 102 cas, 0 écart, environ 1 500 unités reprises |
| `g-avert.py` : résultats ou graphe effacés, vidés, coupés, avec un avertissement dans la crate, en debug et en `--release` | 80 cas, 0 écart |
| `g-bit.py` : un seul bit changé au hasard, puis deux builds | 390 essais, 0 écart |
| `g-conflits.py` : 8 rustc en même temps dans le même dossier, d'autres sources et d'autres options, 53 tués | 50 tours, 0 écart |
| `g-limites.py` : `build` et `test` dans le même dossier, limite commune, fichiers abîmés | 0 écart |
| `g-fils.py` : fils actifs à la fois dans tous les rustc de `hub`, 12 tâches, sans → avec le graphe | à froid, pointe 17 → 19 et 99 % du temps sous 13 ; après une modification, pointe 21 → 21 |
| `tests/ui` avec `-O`, le cache et le graphe, trois passages ; au dernier, chaque résultat repris est recalculé et comparé (`-Zincremental-verify-ich`) | 21 993 passés et 138 échecs à chaque passage, tous parmi les 140 déjà connus avec ces options ; 15 200 unités reprises par le graphe aux deux derniers |

**Ce que ces essais ont trouvé, corrigé depuis**
- **Le graphe servait sans les résultats qui vont avec** si `query-cache.bin` manquait : rustc plantait, ou prenait un type pour une erreur. Le rustc officiel plante aussi, en incrémental. Maintenant c'est les deux ou aucun.
- **Un bit changé** dans un bloc compressé donnait un autre programme sans erreur, 1 fois sur 80, ou un plantage.
- **Cinq endroits lançaient une requête en tenant un verrou** : quatre dans les messages mis de côté (le rustc officiel aussi, en incrémental), un chez nous. Une requête peut attendre un autre fil, qui attend un jeton, qu'un troisième
  tient en attendant le verrou. Jamais vu bloquer, corrigé quand même : avec le graphe, ces endroits servent aussi en `--release`.
- **Un rustc vidait l'ancienne session d'un autre** qui avait d'autres options, sous ses pieds.
- **Une fonction déplacée faisait refaire son unité pour rien.**
- **Des erreurs affichées deux fois, et une note perdue dans les macros.** Le rustc officiel fait pareil en incrémental : une position y est relative à un élément, et deux messages identiques pour l'œil ne le sont plus pour lui. En `--release`
  c'était une régression. `tests/ui` ne pouvait pas le voir, `corpus.py --mode release-graphe` si : il compile chaque fichier comme Cargo, deux fois, à travers le graphe.
- **L'erreur d'un `global_asm!` faux avait une ligne brute de LLVM en trop** dès que le cache des unités servait, depuis `uni-v8` : mon calcul de clé faisait assembler le module une deuxième fois.

**Pas un défaut du graphe** : une fonction décalée d'un multiple de 256 colonnes sur sa ligne gardait son ancienne position en debug incrémental. `g-colonne.py` le retrouve 45 fois sur une version sans le correctif, et jamais en `--release` : le
graphe y lit le texte de la ligne et la vraie colonne.

**Un piège pour comparer à l'octet** : certaines dépendances ne sont jamais deux fois pareilles, avec le rustc officiel aussi. `age` en est une : une macro procédurale y parcourt une `HashMap`. Il faut les mêmes dépendances déjà compilées des deux côtés.

## Ce qui reste
- **Un bloc n'est pas lu à la demande** : le graphe entier est décompressé à chaque build, et va dans de la mémoire à part au lieu du cache du disque. La pointe reste un tiers à moitié sous celle du cache seul.
- **Les résultats du frontal, 350 Mo sur la grosse crate**, sont relus en entier pour quelques valeurs : des blocs lus à la demande y gagneraient le plus.
- **Pas vérifié** : une autre machine que x86-64 Linux.
