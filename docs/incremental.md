# Branche `incremental` : où j'en suis (29/12/2026, 15 h 40, arrêté sur demande : trop de calcul en journée)

Sujet : recompilation incrémentale d'une grosse crate unique (`bench/fleet`, 106 000 lignes).

**En une phrase** : six correctifs, compilés ensemble ; `tests/incremental` passe ; un seul point mesuré (une constante changée : −35 %
d'instructions) ; la cible (÷ 4) n'est **pas** atteinte, et il manque l'essai le plus important : incrémental = à froid sur `fleet`.

## Où
- Sources : `ows`, `~/.cache/rustc-rapide/src/patch-inc`, branche `incremental` = `9092ef0`, posée sur `df6faae`. Rien en attente.
- `incremental-i1` (`30129cf`) : le commit exact dont sort `tc/i1`. Même arbre que `9092ef0` (`git diff` vide) ; j'ai seulement rangé les « wip ».
- Construction : `workstation`, `~/.cache/rustc-rapide-inc` (sources, `build/` chaud, `tc/i0` = `df6faae` sans mes correctifs, `tc/i1` = avec).
  Les deux ont été faits **sans PGO** : à comparer entre eux, jamais à `tc/1.100.1`.
- Scripts : `~/.cache/rustc-rapide/outils-inc/` sur `ows` (copie de ceux de `workstation`).
- Pas encore intégrés : `dc19474` (tête de `rapide`) et `coupure`. Conflits probables dans `rustc_metadata` et `passes.rs`, peu ailleurs.

## Les commits
Aucun n'a été compilé seul, seulement les six ensemble. Pour un tableau par correctif, il faut construire chaque étape.

| Commit | Ce qu'il fait |
|---|---|
| `4164d41` | Découpage : `instantiation_mode` calculé une fois par élément, au lieu d'une fois par arête. Sert aussi à froid. |
| `357e212` | Cache de requêtes en deux fichiers : `query-cache-base.bin` (figé, lien dur d'une session à l'autre) et `query-cache.bin` (le neuf). Plus de décodage ni de réécriture de l'inchangé. Tout est réécrit si moins de la moitié de la base sert encore, ou si le second fichier dépasse la moitié du premier. |
| `3b8adc7` | Graphe de dépendances : un nœud garde son indice, `dep-graph-base.bin` est projeté en mémoire, on n'écrit que nœuds neufs, changés, disparus. Nouveau fichier `dep_graph/store.rs`. **Le plus risqué : à relire en premier.** |
| `cbe29a5` | Dérives pures réutilisées : `serde_derive` ≤ 1.0.230 et `thiserror-impl` ≤ 2.0.27, reconnues au chemin `registry/src/index.crates.io-*/`. J'ai cherché env, fichiers, horloge, hasard dans leurs sources par `grep` (versions présentes sur `ows` seulement), pas relu ligne à ligne. Les autres dérives s'exécutent toujours. |
| `c37e75e` | `collect_and_partition_mono_items` devient une requête suivie, gardée sur disque. Nouveau modificateur `cache_key_on_disk`, pour relancer `items_of_instance` et `size_estimate`. `-Zprint-mono-items` et `-Zdump-mono-stats` deviennent « suivies ». |
| `9092ef0` | `is_trivial_const` : pas de requête pour ce qui n'est pas une constante. |

`HEADER_FORMAT_VERSION` vaut `0x5201` : à changer dès que le format des fichiers incrémentaux change.

## Vérifié avec `i1`
- `juste.sh` : 11 sur 11. `tests/incremental` : 180 sur 180. `tests/codegen-units` : 46 sur 46.
- `run-make` choisis (`suites.sh`) : 20 sur 21. Échec de `reproducible-build-2` : « failed to get bitcode from object file for LTO ».
  Mon hypothèse, **non vérifiée** : ça vient de `3860a86` (`rapide`), pas de moi. Une crate faite par Cranelift n'a pas de bitcode, et
  `hybrid.rs::is_eligible` ne regarde pas `embed-bitcode`. À trancher avec `i0` :
  `rustc reproducible-build-aux.rs && rustc reproducible-build.rs -Clto=fat -L.` dans une copie du dossier de l'essai.
- `tests/ui` : **interrompu** ; 15 840 passés, 195 ignorés, aucun échec affiché jusque-là. À refaire en entier.

## Pas vérifié
- **Incrémental = à froid sur `fleet`, octet pour octet** : `valide.sh i1` est prêt, jamais lancé (ni même essayé).
- Deux builds identiques ; mêmes messages sur du code cassé (type, emprunt, macro, import) ; mode `check` ; plusieurs fils (tout est à `-j 1`).
- Les essais unitaires de `rustc_interface` (`src/tests.rs` modifié, jamais compilé) et `tidy`.
- Base manquante ou abîmée : prévu (avertissement, puis on repart de zéro), jamais essayé.

## Mesures
`minc.py`, `fleet`, `build --lib`, un fil. **Seules les instructions sont fiables** : la machine était à 15-40 de charge.

| Modification | `i0` instructions | `i1` instructions |
|---|---|---|
| à froid (une mesure) | 404,4 G | 406,1 G |
| une constante | 41,3 G | **26,8 G** (−35 %) |
| une ligne de plus | 85,6 G | pas mesuré (coupé par l'arrêt, pas une erreur) |
| un appel générique de plus | 122,5 G | pas mesuré |
| rien (lignes vides en fin de fichier) | 37,4 G | pas mesuré |

- Temps et CPU (`const` : 23,9 s contre 24,1 s de CPU) : **ne pas s'en servir**, les deux ont tourné sous des charges différentes.
- RAM propre, `const` : 1 834 → 1 070 Mo ; à froid 2 989 → 2 007 Mo. **Douteux** : la machine utilisait son échange, que le script ne comptait pas.
  Le gain à froid n'a pas d'explication, donc je n'y crois pas. `enrobe.py` compte maintenant l'échange (corrigé après ces mesures).
- Graphe officiel de `fleet` : 5,7 M de nœuds, 56 M d'arêtes, 387 Mo ; cache 230 Mo ; métadonnées 63 Mo. Détail par type : `graphe.py`.
- Profil par fonction d'`i0` (`logs/perf-i0.txt` sur `workstation`) : plat. `try_mark_green` et sa récursion font 6,4 %, rien d'autre ne dépasse 1,4 %.

## Ce que j'ai appris
- Changer une constante est le cas le plus favorable. Ajouter une ligne coûte 2 fois plus, un appel 3 fois plus, et c'est ce qu'on fait en
  travaillant. Je n'ai **pas** cherché pourquoi. Piste : `projects.rs` fait 392 Ko, donc une grosse unité à refaire.
- `c37e75e` ne sert que si la fonction modifiée garde les mêmes appels et la même taille. Sinon collecte et découpage sont refaits en entier.
- Les métadonnées sont réencodées à chaque changement de corps, car `compute_hir_hash` lit tous les corps.

## Écarté, et pourquoi
- `-Zcache-proc-macros` pour toutes les dérives : rien ne permet de voir qu'une dérive lit l'environnement ou un fichier.
- Réutiliser les métadonnées en ne corrigeant que leur empreinte : les positions y sont en octets, donc faux dès qu'une ligne change de longueur.
- Ne pas abaisser en HIR ce qui n'a pas bougé : il faudrait une empreinte de l'AST et des résolutions, qui n'existe pas. Trop risqué.
- Copier `build/` depuis `workstation2` : 1,3 Mo/s vers `workstation`. Tout y a été téléchargé et reconstruit.
- Plus de fils : pas commencé. Le balayage 1/2/4/8 et `default_frontend_jobs` restent à faire.

## Prochaine étape exacte (la nuit, machine calme)
Sur `workstation`, dans `~/.cache/rustc-rapide-inc`, une chose à la fois. `tc/i1` est déjà prêt, rien à reconstruire.
1. `./valide.sh i1` : les lignes `A-froid`, `A-inc` et `A-froid2` doivent donner les mêmes empreintes `rlib` et `rmeta`. Si seul `A-inc` diffère,
   refaire avec `i0` avant d'accuser ces correctifs.
2. `./x.sh t-ui test tests/ui --stage 1 -j 8 --no-fail-fast`, puis l'essai LTO ci-dessus avec `i0`.
3. `./minc2.py i0 build -n 3 -j 1` puis la même chose avec `i1`, puis `check`. Refaire `i0` aussi : ses chiffres de RAM sont à jeter.
   Ajouter `froid` à la liste des modifications pour le build à froid.
4. `./profmod.sh i1 ligne` et `./profmod.sh i1 appel` (jamais essayé) : quelles requêtes sont refaites à tort. C'est là qu'est le prochain gros gain.
5. `-j 1`, `2`, `4`, `8` avec `minc2.py`, à froid et en incrémental, pour régler `default_frontend_jobs`.
6. Rebaser sur la branche commune, puis `./enchaine.sh <nom>` (construit et fige ; 12 min sous charge).

Piège : ne jamais refaire `tc/<nom>` pendant qu'il sert. Cranelift relance `rustc` pour l'assembleur et plante si le fichier a disparu.
Place prise sur `workstation` : `target/` 5,4 Go et `tc/` 1,6 Go. Rien n'a été supprimé.
