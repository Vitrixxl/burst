# Corriger un programme au lieu de le relier (`raccord`)

## En bref
Après une petite modification, rustc écrit dans le programme déjà lié ce qui a changé, sans lancer l'éditeur de liens. Code : `compiler/rustc_codegen_ssa/src/back/raccord/`
(`mod.rs` explique tout) et `src/tools/cargo/src/compiler/raccord.rs`. **Au moindre doute, le lien ordinaire de l'utilisateur**, avec son éditeur et ses options, sans rien afficher.
- `CARGO_RACCORD=0` : jamais. Les programmes déjà corrigés sont reliés, et redeviennent ordinaires.
- `CARGO_RACCORD_LOG=<fichier>` : une ligne par lien, `patched` avec le détail, ou `linked` avec la raison.
- `RUSTC_RACCORD_CHECK=1` (essais) : relie aussi en entier (`raccord-…/usual`), compare, et échoue au premier écart.
- `RUSTC_RACCORD_ALL=<dossier>` (essais sans Cargo) : l'état de tous les programmes.

## Ce que veut dire « le même programme »
Un programme corrigé n'a pas les octets de celui de l'éditeur de liens. Il est dit équivalent quand, pour chaque fonction et chaque statique présentes dans l'ordinaire (`check.rs`) :
mêmes octets, chaque adresse menant à la même chose, comparée à son tour ; même déroulement et même table d'exceptions ; une seule adresse par fonction ; mêmes droits en mémoire ;
mêmes corrections au chargement ; débogage de chaque objet identique, aux adresses où sont vraiment les fonctions.

Ce qui le distingue d'un programme ordinaire :
- de la place vide : 1 Mo pour un petit programme, 7,5 Mo pour un gros, et des symboles `raccord_…` dans `nm` ;
- le code et les données qui ne servent plus, jusqu'au prochain lien complet ;
- un `build-id` à lui. Deux dossiers `target` avec le même code n'ont donc pas forcément le même fichier.

`--release` n'est jamais concerné, ni `cargo install`, ni une CI, ni les scripts de construction. Pour publier ou comparer un programme de développement : `CARGO_RACCORD=0 cargo build`.

## Quand c'est le lien ordinaire
- Un objet fait par LLVM a changé : crate avec `asm!` ou autre chose que notre générateur ne sait pas faire, `target-cpu`.
- Symbole public (`no_mangle`) ajouté ou retiré, statique qui change de taille ou neuve avec des adresses modifiables, variable de fil neuve, constructeur (`ctor`, `inventory`) ajouté ou retiré.
- Fonction du système ou de C jamais utilisée jusque-là ; bibliothèque C ou `.so` modifiée, même réécrite sur place.
- Plus de place : après une cinquantaine de modifications qui ajoutent toutes des noms.
- Option de lien inconnue, `opt-level` au-dessus de 0, `split-debuginfo`, `crt-static`, sans `--gc-sections`, éditeur de liens dont le résultat ne nous va pas : `ld` de GNU (jette une partie de la réserve), `wild` (ne trie pas les corrections du chargeur). `mold` et `lld` vont.

## Essais
- `raccord.py <chaîne>` : 95 cas sur un petit projet : suites de modifications avec ce qui doit arriver à chaque lien, sorties, traces et `gdb` comparés à un build à froid ; cas tordus ; 29 jeux d'options (`debug`, `strip`, `panic`, `target-cpu`…).
- `hasard.py <chaîne> <copie d'un projet> <motif> --ou <dossier>` : modifications au hasard dans un vrai projet, sans jamais repartir de zéro.
  Vérifie aussi que ce qui a été retiré des sources n'est plus dans aucun programme.
- `partagees.py <chaîne>` : fonctions génériques qui passent d'une crate à l'autre, builds faux ou tués compris ; `asm_va_et_vient.py` : assembleur ajouté puis retiré dans une fonction générique.
- `disque.py` : temps, instructions, octets écrits et place prise sur un vrai disque.
- `relier.py`, `semis.py` et `coupure.py` tournent avec le contrôle allumé et comptent les corrections.
- `suite-liens.sh <journal> tests/run-make` (dossier parent) : une suite officielle avec chaque programme corrigé ou réservé, puis comparé. `tests/run-make` passe par `bin/cc`, donc par `mold`.
  Sous contrôle, y échouent sans que ce soit un défaut : les essais dont l'éditeur de liens est un faux, et `reproducible-build`, qui compare les arguments de l'éditeur (le chemin de `raccord.o` est tiré au hasard, comme celui de `symbols.o`).
