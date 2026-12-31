# Un regard neuf sur le build à froid (31 décembre 2026)

Mené sans avoir participé au projet, pour chercher ce qui manquait. **Rien de caché ne vaut un facteur 2 : à froid, le travail est plat.** Une seule piste dépasse 10 % sans rien changer aux
programmes : **ne pas lire les corps de fonctions que personne ne demande**. Prototype sur la branche `regard` (470 lignes), éteint par défaut, pas réuni.

## Six PR de rustc essayées, quatre gardées (31 décembre, soir)
Branche `reports`, un commit par PR, sur `uni7` (`2ad3aaa2`). Chaque PR construite et mesurée à part, un fil par rustc, deux passages : les instructions sont justes à 0,1 % près.

| PR | `hub` à froid | Grosse crate et dépendances à froid | Grosse crate, un corps modifié | |
|---|---|---|---|---|
| [#163857](https://github.com/rust-lang/rust/pull/163857), positions compressées autrement | −0,37 % | −0,34 % | **−4,2 %**, `check` −5,4 % | gardée |
| [#163628](https://github.com/rust-lang/rust/pull/163628), dernière position parente gardée | −0,03 % | −0,08 % | −0,6 %, `check` −0,8 % | gardée |
| [#164484](https://github.com/rust-lang/rust/pull/164484), tables de métadonnées creuses | +0,10 %, **RAM −4,3 %** | +0,09 %, **RAM −3,8 %** | sans effet : seulement hors incrémental | gardée |
| [#166384](https://github.com/rust-lang/rust/pull/166384), un cache en moins | −0,23 % | −0,24 % | pas mesurée à part | gardée |
| [#165396](https://github.com/rust-lang/rust/pull/165396), internement par sorte de type | +0,04 % | +0,07 % | | jetée |
| [#165112](https://github.com/rust-lang/rust/pull/165112), constantes simples sans MIR | −0,08 % | −0,05 % | | jetée : aucun gain, et elle change le texte des erreurs de cycle |

- **Ensemble** : −0,52 et −0,57 % d'instructions à froid, −5,1 et −4,6 % de RAM moyenne par rustc, 43 Mo de métadonnées en moins par projet (228 → 185, 340 → 297). La plus grosse crate de `hub` : 676 → 638 Mo ; celle de
  l'autre projet ne bouge pas.
- La version des métadonnées passe de 112 à 113, dans rustc **et dans Cargo** : un Cargo d'avant avec ce rustc ne reconnaît plus une interface inchangée et recompile une crate de trop.
- **Messages identiques à l'officiel** : `faux` 160 sur 160, et 32 cas de constantes en cycle ou simples (`essais/corps/cycles`). `juste` passe.
- `tests/ui` : 22 129 passés. `large-byval-align` échoue comme avant. `nofile-limit` aussi, mais c'est **`mold` 3.1.0** : il relie mal un programme statique non déplaçable (`+crt-static -Crelocation-model=static`), qui plante au
  démarrage, avec le rustc officiel aussi. `ld` et `lld` le relient bien.

## Où part le travail
Profil de tous les processus de `hub`, 300 crates, `build` à froid, version de `uni7` du matin, 640 G d'instructions :

| | Part |
|---|---|
| Crates de crates.io, pour le programme | 61 % |
| Crates de crates.io, pour les macros et les scripts | 14 % |
| Espace de travail | 16 % |
| Compilation de C (`zstd`, `ring`) et assembleur | 8 % |
| Édition de liens, Cargo | 1 % |

- **Aucun point chaud.** Sur 133 000 corps vérifiés, les 1 000 plus lourds font 28 % du temps ; aucune fonction de rustc ne dépasse 1,5 %.
- **62 % des fonctions des dépendances ne sont demandées par personne** (`hub` et la grosse crate donnent le même chiffre), et pourtant chacune est lue, déroulée, résolue, vérifiée, compilée.
- **Une seule crate, `zlib_rs`, prend 4 % du build à calculer des constantes.** Sa table CRC fait 600 000 tours de boucle, à 22 000 instructions le tour. Le rustc officiel fait pareil.
- **Les instructions cachent un défaut du processeur** : 35 à 40 % de sa capacité est perdue à attendre le code de rustc (25 défauts de cache d'instructions pour 1 000), 16 à 20 % en branchements mal prédits.
  Le rustc officiel fait pareil. Rien de simple ne l'enlève (voir le tableau).

## Le prototype : les corps à la demande
**L'idée.** Un build complet note ce que chaque crate demande aux autres. La fois suivante, l'analyseur syntaxique saute d'un bloc les corps que personne ne demande. Ils ne sont donc ni lus, ni déroulés, ni
résolus, ni vérifiés, ni générés, et leur `.rmeta` dit qu'ils manquent.

**Un oubli ne peut pas donner un programme faux** : demander le code intermédiaire ou le code machine d'un corps absent arrête la compilation avec `missing body`, dans la crate comme dans celles qui l'utilisent.
Cargo n'a plus qu'à recompiler cette crate en entier (à écrire). Les outils existants (`cargo-slicer`) coupent après la vérification des types et mettent un `abort()` : un oubli y fait planter le programme.

Même rustc avec et sans la liste, `-j5`, crates seulement de crates.io, deux passages alternés. D'autres agents travaillaient sur la machine (charge de 9 à 23 pour 12 fils), donc **les
secondes ne prouvent rien** : le temps mur va de −39 à +21 % selon le passage, le CPU de −34 à +5 %. À refaire au calme.

| À froid | Instructions | RAM de pointe, par passage | Dossier `target` |
|---|---|---|---|
| `hub`, `build` | 634 → 528 G (**−17 %**) | 960 → 1 139 ; 1 156 → 1 110 Mo | 1 815 → 1 643 Mo |
| Grosse crate et ses dépendances, `build` | 705 → 611 G (**−13 %**) | 3 087 → 2 985 ; 3 006 → 3 025 Mo | 1 922 → 1 827 Mo |
| `hub`, `--release` sans LTO, un seul passage | 2 083 → 1 763 G (**−15 %**) | pas mesurée | pas mesuré |
| `hub`, `check` | 488 → 346 à 356 G (**−27 à −29 %**) | 864 → 706 ; 779 → 758 Mo | 484 → 452 Mo |
| `hub`, `build`, en ne revérifiant pas non plus les emprunts du registre | 634 → 493 G (−22 %) | 960 → 1 254 ; 1 156 → 1 154 Mo | 1 650 Mo |

- **La RAM de `hub` en `build` n'est pas tranchée** : entre −4 et +19 % d'un passage à l'autre, alors que le rustc de référence varie lui-même de 960 à 1 156 Mo. À remesurer sur une machine calme avant toute décision.
- **Vérifié** : `essais/corps/corps.py` retire chaque corps un par un d'un modèle de 53 fonctions de toutes sortes (génériques, `const`, `async`, traits, macros, `static`, C, `inline(always)`), avec et sans optimisation. 106 retraits :
  93 arrêts `missing body`, 13 programmes identiques, **0 faux**.
- **Vérifié** : les 6 programmes de `hub` avec et sans la liste, 262 000 fonctions comparées instruction par instruction : 99,9 % sont identiques. Les différences des deux plus petits programmes sont toutes
  expliquées (même appel, direct ou par pointeur ; données lues comme du code ; nom d'une fonction en assembleur) ; celles des quatre autres, environ 290, n'ont pas été dépouillées.
- **Pas vérifié** : `tests/ui` et la suite de Cargo avec ce code, même éteint. Éteint, `faux` donne 160 sur 160 et `juste` passe.
- **En `--release`**, la liste doit réunir celle du build de développement : rustc fond de petites fonctions dans d'autres, et le journal ne voit pas cette demande. Les programmes obtenus n'ont pas été comparés ; ils pèsent 9 % de moins, débogage
  compris, ce qui reste à expliquer.
- **À regarder** : Cargo demande à rustc de signaler les dépendances inutilisées ; une dépendance citée seulement dans un corps sauté passe maintenant pour inutilisée.

### Ce que ça change pour l'utilisateur, à décider
1. **Une erreur dans un corps que personne ne demande ne s'affiche plus.** Ça ne peut arriver que si cette crate n'a jamais été compilée en entier avec les mêmes options. En n'utilisant la liste que pour une crate déjà vérifiée en
   entier ici (même somme, mêmes options, mêmes dépendances), aucune erreur ne se perd.
2. **Une crate jamais vue ne gagne rien** : il faut l'avoir compilée une fois. Le gain vient après, là où le magasin ne sert pas : autre profil, autre cible, `check` après `build`, nouvelle version de rustc, `cargo clean`.
   La clé d'un corps est le contenu de son fichier et sa place : après `cargo update`, les fichiers inchangés gardent leurs clés ; les autres devraient être lus en entier (aujourd'hui, une clé inconnue est sautée : à changer).

### Ce qu'il a appris
- Vider les corps **dans les sources**, avec la même connaissance, ne donnait que −12 % : la moitié des corps viennent de macros, et un corps vide coûte encore 0,7 M d'instructions.
- Deviner les corps utiles **d'après les noms**, sans build précédent, n'en écarte que 13 à 17 %, au lieu de 62 : `new`, `get` et `len` sont cités partout.
- Une fonction seulement *mentionnée* dans du code mort est demandée aussi : rustc y vérifie les constantes.
- Du code généré par un script vit dans `target` : la clé ne peut pas contenir de chemin.

## Toutes les pistes, de la meilleure à la pire
Part de tout le build de `hub` à froid, sauf mention.

| Piste | Plafond, et comment il est mesuré | Vraisemblable | Risque | Coût |
|---|---|---|---|---|
| **Corps à la demande** | prototype : −13 à −17 % en `build`, −27 % en `check`, −15 % en `--release` | idem | faible pour les programmes ; erreurs : voir plus haut | moyen : la partie Cargo reste à écrire |
| **Ne pas revérifier le registre** (emprunts, lints, visibilité) | prototype, seul : −9 % ; avec la liste : 4 à 5 points de plus | idem | une erreur d'emprunt d'une dépendance ne s'affiche plus | fait, un bit par vérification |
| **Interpréteur de constantes** : opérations préparées d'avance au lieu de relire le MIR | profil : 7,8 % | 4 à 6 % | moyen : doit refuser les mêmes choses | moyen : un second moteur d'exécution |
| **Reporter six PR de rustc, sorties après la 1.100** : [#163857](https://github.com/rust-lang/rust/pull/163857) et [#163628](https://github.com/rust-lang/rust/pull/163628) (positions), [#164484](https://github.com/rust-lang/rust/pull/164484) (tables de métadonnées creuses), [#165396](https://github.com/rust-lang/rust/pull/165396) et [#166384](https://github.com/rust-lang/rust/pull/166384) (internement), [#165112](https://github.com/rust-lang/rust/pull/165112) (constantes simples) | leurs mesures officielles, en moyenne : −1,0, −0,4, +0,4, −0,5, −0,3 et −1,7 % d'instructions ; RAM −1,8, −3,8, −1,3 et −3,7 % pour quatre d'entre elles | −3 % **et environ −8 % de RAM** | faible, déjà relues ; conflits avec nos métadonnées | petit |
| **`#[derive]` intégrés construits directement en MIR** | profil par nom de fonction : 10 % du travail sur les corps, soit 4 % | 2 à 3 % | moyen | gros : une dizaine de traits |
| **Fonctions courantes de la std générées d'avance** (`Vec<u8>`, `String`…) | symboles comptés : 19 % du code produit est de la std sur la std ; 5 000 fonctions en couvrent 14 % | 3 % | vérifications de débordement et d'UB à garder | moyen |
| **Crates critiques sur les cœurs rapides** du PC principal | un cœur lent n'est que 20 % plus lent | 2 à 4 % du temps, 0 en CPU | nul | petit ; pas mesuré, machine occupée |
| **Démarrage et sortie de rustc** | 22 ms de CPU pour une crate vide, 350 fois : 4 % du CPU, moins de 1 % des instructions | 1 à 2 % du CPU | nul | petit |
| **Crates compilées deux fois** (programme et macros) | 15 crates : 2,6 % | 1 % | faible | petit |
| Allocateur | profil : 3 à 6 % | 2 %, au prix de RAM | | écarté |
| Pages de 2 Mo pour le tas (`thp:always`) | essai : −2 % de CPU | | +10 % de RAM | écarté |
| Appels directs au lieu de la table GOT : 468 000 instructions réécrites dans le binaire | essai : −0,3 à −0,7 % de cycles | | | écarté |
| Pages de 2 Mo pour le code | compteurs : 1,3 % des cycles | | | écarté |
| Relire les métadonnées de `core`, `serde`… dans 300 processus | profil : 2 à 3 % | | | écarté |
| Exécuter les macros procédurales, lire leurs jetons | profil : 0,4 % | | | écarté |
| Compiler le C autrement | profil : 8 %, mais le magasin le garde déjà | | | écarté |

**Pas mesurés**, faute de machine calme : l'attente du disque et les cœurs inoccupés (pour ceux-ci, [precoce.md](precoce.md) donne déjà −13 % au simulateur).

## Ailleurs
- **Équipe de rustc** : ses gains de 2026 sont des petites touches additionnées, −3 à −5 % tous les deux mois ([juillet](https://nnethercote.github.io/2026/07/31/how-to-speed-up-the-rust-compiler-in-july-2026.html),
  [septembre](https://nnethercote.github.io/2026/09/30/how-to-speed-up-the-rust-compiler-in-september-2026.html), [novembre](https://nnethercote.github.io/2026/11/04/how-to-speed-up-the-rust-compiler-in-november-2026.html)).
  [Décembre](https://nnethercote.github.io/2026/12/22/how-to-speed-up-the-rust-compiler-in-december-2026.html) recule de 0,9 % à cause du nouveau solveur de traits.
- **« Crate slicing »**, objectif 2026 de rustc, est sans doute le « changement au gain encore plus significatif » dont parlait l'ami : [1,4 à 30 ×](https://goals.rust-lang.org/2026/roadmap-fast-builds.html) annoncés. L'auteur de
  [`cargo-slicer`](https://yijunyu.github.io/cargo-slicer/benchmarks.html) a retiré plusieurs de ses chiffres (5,1 × devenu 1,26 ×). Ses gains viennent de LLVM en `--release` : −4 à −29 % de temps, et +2 à +4 % sur deux projets.
- **[`hint-mostly-unused`](https://blog.rust-lang.org/inside-rust/2025/07/15/call-for-testing-hint-mostly-unused)** : −23 à −51 % en `--release` sur des crates énormes et peu utilisées. Ne saute que la génération.
- **Zig** n'analyse pas une fonction que personne n'appelle, et [n'en montre pas les erreurs](https://ziggit.dev/t/lazy-compilation-causing-no-compile-errors-within-unused-functions-is-a-headache/11821) : ses utilisateurs s'en plaignent.
- **[TPDE](https://arxiv.org/abs/2505.22610)**, 8 à 24 fois plus rapide que LLVM sans optimisation : notre générateur en une passe joue déjà ce rôle, et il ne reste que 6 % dans la génération des dépendances.

## Les chantiers que j'ouvrirais
1. **Finir les corps à la demande** : la liste rangée à côté du magasin, seulement pour une crate déjà vérifiée ici, et la recompilation entière quand un corps manque. En `--release` sans LTO, le prochain gros sujet, il
   retire aussi du travail à LLVM.
2. **L'interpréteur de constantes** : 4 à 6 % sans aucune question à trancher, et `zlib_rs` est dans les deux projets mesurés.
3. **Reporter les six PR récentes** : le meilleur rapport entre le gain et le risque, et la seule piste de la liste qui fasse baisser la RAM d'un `build`.

Outils : `outils/regard/` (profil de tous les processus, liste des corps, comparaison de programmes fonction par fonction).
