# Essais du magasin commun des dépendances

- `magasin.py <cargo> <rustc> [-j N] [-k filtre] [--garde]` : une quarantaine de cas sur un registre local de crates piégées (`registre.py`), chacun avec son propre `CARGO_HOME`. Chaque programme est comparé à celui
  d'un build avec `CARGO_MAGASIN=0`. Environ 2 minutes. `coupures` demande **notre** rustc, les autres marchent aussi avec l'officiel. `--garde` laisse les dossiers des cas ratés dans `target/mag-*`.
- `mesure.py <projet> <chaîne> -s sccache,magasin,worktree,contexte,nettoye,froid,froid-magasin,nul -q build|check|release [--cargo X --nom Y]` : temps, CPU, instructions et RAM, sur une copie du projet dans
  `target/mesure-*`. Attend que la machine soit calme avant chaque passage. `worktree` change de dossier à chaque fois, `nettoye` fait `cargo clean` avant.
- `ensemble.py <projet> <chaîne> <N> [0]` : N dossiers du même projet en même temps. `pareil_reel.py <projet> <chaîne>` : les exécutables d'un vrai projet, avec et sans magasin, section par section.
- `../../vite.sh build --bin cargo` puis `../../testsuite.sh magasin::` : Cargo seul en debug et ses essais. `__CARGO_TEST_MAGASIN=1 testsuite.sh` force le magasin dans toute la suite : une quarantaine d'échecs
  attendus, des chemins affichés ou des « Compiling x » en moins.
- Pourquoi une unité n'est pas partagée : `CARGO_LOG=cargo::compiler::magasin=info` (`debug` pour ce qui est refusé dès le plan).

## `tc/base` n'est pas le même partout
Sur `archlinux`, `tc/base` est le rustc **officiel, optimisé** (PGO et BOLT). Sur `ows` et `workstation2`, c'est celui de l'utilisateur, compilé sans ces optimisations, donc plus lent. Les gains mesurés sur
`archlinux` contre `base` sont donc **plus petits** que ceux de l'utilisateur.
