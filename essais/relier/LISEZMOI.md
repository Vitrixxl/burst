# Relier un exécutable sans le recompiler (branche `relier`)

## En bref
Quand une dépendance locale change d'une façon qu'un exécutable ne peut pas voir (mêmes interfaces, mêmes faits : voir `docs/coupure.md`), son propre code serait
le même. Cargo relance alors rustc en mode « relier seulement » : ni lecture des sources, ni génération de code. Vaut pour les binaires, exemples, essais
(`cargo test`), scripts de construction et cdylib du dépôt local.

## Comment ça marche
- **À chaque compilation d'un exécutable**, Cargo donne `RUSTC_KEEP_FOR_LINK=<dossier d'empreintes>/link-<unité>` et `RUSTC_INTERFACE_USES`. rustc y met ses objets
  (liens durs, donc pas de place en plus en incrémental) et un fichier `state` : ligne de commande, dossier, sysroot, dates de la std, modules, `CrateInfo`.
  Code : `compiler/rustc_codegen_ssa/src/relink.rs`.
- **Quand l'unité n'est à refaire qu'à cause de dépendances locales**, `InterfaceCheck` compare, une fois ces dépendances finies. Si rien n'a changé pour elle,
  la même commande part avec `RUSTC_LINK_AGAIN` à la place. Code : `src/tools/cargo/src/compiler/relink.rs`.
- **Au moindre doute, on recompile.** rustc ne garde rien (LTO, débogage séparé, autre chose qu'ELF, `--emit` en plus…), ou refuse avec le code 75 avant d'avoir
  rien fait (commande, dossier ou std changés, fichier manquant), et Cargo enchaîne sur une compilation normale.
- Les avertissements sont répétés depuis le cache ; ceux de l'éditeur de liens en sont retirés, puisqu'il les redit.
- Les dates de Cargo (`invoked.timestamp`, `dep-…`) ne bougent pas : une source modifiée pendant ce temps reste vue comme modifiée.
- `CARGO_SPARE_UNITS=0` coupe tout. `CARGO_LOG=cargo::compiler::relink=debug` dit ce qui est relié ; `…::fingerprint=debug` dit ce qui l'empêche.

## Essais
- `relier.py <chaîne> [-j N] [-k filtre]` : 122 cas ; chaque programme comparé octet pour octet à une recompilation forcée, puis à un build à froid au même endroit.
  Options : `--siens`, `--release`, `--llvm`, `--bfd`, `--sans-inc`, `--hasard N`.
- `verifie.sh <chaîne>` lance tout, par vagues ; bilan dans `logs/relier/<chaîne>-bilan.txt`.
- `serie.py <projet> <build|check> <n> <chaînes…>` : chaînes alternées ; avec `CIBLES=/dev/shm/…`, sans le bruit du disque.
- `cargo-seul.sh <chaînes…>` : Cargo jusqu'au graphe des unités. `prof/prof.c` et `prof.py` : profil sans droits, là où `perf` est refusé.

## Bugs trouvés en route, déjà présents dans `t6`
1. **Programme faux** : une crate qui utilise une macro procédurale réexportée par une autre était sautée quand seule une dépendance de la macro changeait.
   Une macro n'a pas de métadonnées comparables : on compare maintenant la date de son `.so`.
2. **rustc plantait** en enregistrant le cache de requêtes incrémental (constante pointant vers une statique). Vu en compilant des essais unitaires.
3. **Fait inconnu oublié** à la session suivante si la crate en amont n'avait pas changé : la crate pouvait ensuite être sautée à tort. Trouvé à la relecture.
4. **« Interface qui change pour rien »** (`coupure.md`, « cause non trouvée ») : trois tables des métadonnées (`param_def_id_to_index` des paramètres
   génériques, types associés aux méthodes d'un trait ou d'un impl) étaient écrites dans l'ordre d'une table de hachage. Il changeait quand une fermeture
   décalait des numéros sans rapport, et entre un build à froid et le suivant. Elles ont maintenant un ordre fixe. Trouvé avec une trace temporaire de tout ce
   qui entre dans l'interface (`diff-interface.py`, `imprecision.sh` ; la trace n'est pas dans la branche).

## Écarts connus, sans rapport avec l'édition de liens
- « ligne coupée à longueur égale » : l'incrémental ne redonne pas les octets d'un build à froid ; le 1.100.1 officiel non plus.
- `global_asm!` (deux cas) : vient de la branche `rapide`, pas de l'officiel. L'assembleur fait passer la crate de Cranelift à LLVM, mais les morceaux inchangés déjà
  faits par Cranelift sont repris du cache ; à froid, tout est fait par LLVM. Le programme se comporte pareil ; avec `--llvm`, aucun écart.
- Dossier déplacé : les crates que Cargo garde citent l'ancien chemin dans leur débogage ; `t6` fait pareil.

## Résultats (`t6` → `r11`, `hub`, dans /dev/shm pour ne pas mesurer le disque)
| | Temps | CPU | Instructions | RAM de pointe |
|---|---|---|---|---|
| une modification, médiane de 14 | 1,73 → 1,41 s | 2,4 → 1,1 s | 15,5 → 12,8 G | 838 → 822 Mo |
| première modification après un build à froid (2 fois) | 1,81 → 1,51 s | 2,8 → 1,1 s | 16,9 → 13,0 G | 814 → 759 Mo |
| `check` après une modification, médiane de 16 | 0,53 → 0,46 s | 0,5 → 0,5 s | 2,37 → 2,27 G | 136 → 134 Mo |
| `cargo test --no-run` après une modification (`r7`, médiane de 6) | 5,31 → 4,33 s | 16,9 → 4,1 s | 75,9 → 57,9 G | 1812 → **1868 Mo** |
| à froid (2 fois) | 49,4 → 48,0 s | 404 → 413 s | 842,6 → 842,5 G | 1711 → 1751 Mo |
| Cargo seul, jusqu'au graphe des unités | 180 → 140 ms | 190 → 160 ms | 0,66 → 0,58 G | 87 → 82 Mo |

Le CPU ne compte pas `mold`, qui se détache ; les instructions, si. Suites officielles de rustc sur `d20198e` : `tests/ui` 22 129 passés et 2 échecs connus ; `incremental`, `codegen-units`, `mir-opt` 636 passés et 1 échec connu ; 272 essais
unitaires passés, 0 échec. Suite officielle de Cargo : 4 236 passés, 8 échecs, tous déjà dans `t6` (qui en a 11 sur `archlinux`).

## Réunir avec `magasin`
`magasin` (d719661) contient déjà `tout`. La réunion est **faite et construite**, dans un commit hors de toute branche : `8bcb88b4ba7e`, parents `magasin` et
`relier` (`git merge --ff-only 8bcb88b4ba7e` depuis `magasin`). Les quatre fichiers résolus sont aussi dans `reunion/`. À la main, il y a :
1. `fingerprint/interface.rs` (conflit) : `is_tracked` appelle `can_track`, et `&& build_runner.files().place(unit).is_none()` va **dans `can_track`**. Sinon une
   copie locale rangée au magasin serait suivie et ses objets gardés, donc écrits dans un résultat qui ne doit plus changer.
2. `fingerprint/mod.rs` (conflit) : garder les deux `use`.
3. `ops/cargo_compile/mod.rs` (conflit) : garder la boucle de `magasin`, puis les deux `std::mem::forget` **après** elle (la boucle réutilise `bcx`).
4. `magasin/mod.rs`, dans `job` (**git ne le signale pas**, ça ne compile pas) : `super::rustc(build_runner, unit, exec, None)`.

Essais de la réunion (`tc/mr1`) : `relier.py` 122 sur 122, `coupure.py` 87 sur 87, `hub` relié avec le magasin et identique à l'octet près à une recompilation. Suite de
Cargo : 4 248 passés, 9 échecs : 8 déjà dans `t6`, et `binary_name::targets_with_relative_path_in_workspace_members`, une course de `check` en pipeline déjà dans `t6` (sous
forte charge, l'avertissement d'un programme sort avant celui de sa bibliothèque ; l'officiel ne le fait jamais). Pas de temps mesurés : la machine était partagée.

Pourquoi les deux vont ensemble :
- une unité du magasin n'est jamais « suivie » : si elle change, l'exécutable est recompilé, pas seulement relié ;
- changer de place dans le magasin change l'empreinte et les chemins `--extern` : pas de relien possible non plus ;
- une macro procédurale est jugée à la date de son `.so`. Le magasin ne touche qu'à la date de sa fiche, jamais à celle des résultats. **À garder ainsi** : rafraîchir
  la date d'un `.so` ferait recompiler tout ce qui utilise cette macro.

`a0ffcb7`, `501b295`, `3e1f872` et `0c5567b` corrigent des bugs déjà dans `t6` : à reprendre même sans le reste. Le format des faits passe en v2 et celui de trois tables des
métadonnées change : rustc et Cargo vont ensemble. PGO : `relink.rs` et l'allocateur de Cargo n'ont pas de profil.
