# Où en est le travail (2 janvier 2027, 0 h 30)

**÷ 4 est atteint et dépassé en `--release` après une modification (÷ 7 à ÷ 9), dans un worktree neuf (÷ 16 à ÷ 150) et pour le premier build de développement d'une grosse crate ; ailleurs en développement, c'est ÷ 2,4 à ÷ 3,9 à froid et ÷ 2,6 à ÷ 6,4 après une modification, avec moins de CPU et de mémoire partout.** Le point faible : un premier build en `--release` sans LTO (÷ 1,4 à ÷ 1,7). burst 11 est la version publiée.

## En bref
- `patches/uni.patch` est la source exacte de la version publiée (burst 11), un seul correctif sur les sources officielles. Les autres séries de `patches/` sont des étapes, gardées pour comprendre.
- **Version installable : burst 11**, la chaîne `uni-v11` (`9defe8a0`), `install.sh` ou la release GitHub. Ne pas installer les précédentes : chacune a au moins un cas connu où un programme peut garder de l'ancien code ou de l'ancien contenu (voir leurs notes).
- Ne pas installer non plus celles d'avant `uni-v6`, `uni-v3` comprise : elles peuvent produire des programmes faux (voir « Cranelift comparé à LLVM »).
- `outils/burst/` : la commande `burst`, l’archive de chaque version et son essai (voir « Installer et mettre à jour »). `outils/bascule.sh` fait la même chose pour une chaîne de travail, sans archive.
- `outils/reconstruit.sh <nom>` construit l'état courant, `outils/suites.sh <nom> <ui|inc|cargo|unit>` passe une suite officielle.
- `tc/base` est le rustc de l'utilisateur, celui de sa distribution, sans optimisation par profil. Sur `archlinux`, c'est le rustc officiel, optimisé.

## burst 11 (`uni-v11`, 2 janvier 2027)
Profil refait, ThinLTO et BOLT. Par-dessus burst 10 :
- **Graphe de dépendances en `--release`** ([graphe.md](graphe.md)) : allumé par défaut, `CARGO_RELEASE_GRAPH=0` l'éteint. Sans effet en LTO.
- **Le contenu compte, pas la date ; semis allumé** ([fraicheur.md](fraicheur.md)).
- **Générateur de développement** ([code-dev.md](code-dev.md)) : entiers de 128 bits, vecteurs, petites fonctions des dépendances fondues, une seule porte pour ce qui n'est pas écrit.
- **`cargo test` sans rustdoc** quand la documentation n'a pas d'exemple, sauf avec `RUSTFLAGS`, `RUSTDOCFLAGS` ou sans `debug-assertions`.
- **Premier `check` d'une grosse crate** : jusqu'à douze fils. Chaque fil écrit lui-même ses objets en développement.
- **Corrigé** : `.incbin` et `.include` en `--release` (`bfd62d59`, `b4229cc8`) ; fichier d'une session perdu (`208cfc4b` : 656 pannes provoquées, 0 programme faux, 26 sur 588 avec burst 9) ; ce que les macros lisent sans le dire ; erreur de limite de récursion.
- **Trouvé et corrigé avant de sortir** : `cargo check --release` échouait dès qu'un programme appelait sa bibliothèque (`e5d7653e`, essai `essais/corpus/verifie.sh`, que rien d'officiel ne couvre) ; `RUSTC_WRAPPER=` vide coupait la liaison seule (`268ce33c`) ; exemples de documentation perdus (`e449dcb3`).

**Vérifié sur la version exacte** : suite de Cargo compilée et jouée par elle-même, 4 116 passés et 9 échecs connus ; `tests/ui` 22 109 et 22 connus, sans optimisation 22 107 et 24, `incremental` 178 et 2, `mir-opt` 401 et 10, `run-make` 400 et 3 (même source) ; `faux` 160, `coupure` 134, `relier` 171, `raccord` 95, `magasin` 49, `semis` 64, `voisins` 220 builds,
`fraicheur` 128, `blocs.py` 240 programmes : 0 échec. Corpus de 20 366 fichiers en cinq modes : deux lignes brutes de LLVM en moins, et trois messages plus complets que l'officiel en incrémental. 96 crates, cinq passages chacune (à froid, deux modifications, retour, worktree neuf) : 13 376 essais en développement, 13 368 en `--release`,
13 319 en LTO thin, comme l'officiel (qui plante sur `wide` en LTO) ; `crossbeam-channel` `select2` est instable des deux côtés (8 et 9 sur 60). `natif` : 186 essais.

| Secondes, au calme, 20 fils | À froid | avec burst 10 | Après une modification | avec burst 10 |
|---|---|---|---|---|
| Grosse crate, `build` | 71,6 → 17,7 | 19,1 | 7,55 → 2,40 | 2,40 |
| `check` | 39,0 → 12,5 | 14,9 | 5,02 → 1,82 | 1,77 |
| `test --no-run` | 89,1 → 22,7 | 24,4 | 9,24 → 3,02 | 3,02 |
| `build --release` | 136,2 → 81,5 | 76,2 | 98,1 → 12,1 | 21,0 |
| `hub`, `build` | 27,2 → 8,8 | 8,8 | 1,39 → 0,39 | 0,46 |
| `check` | 15,3 → 6,3 | 6,4 | 0,64 → 0,25 | 0,25 |
| `test --no-run` | 31,7 → 12,9 | 12,1 | 3,74 → 0,58 | 0,58 |
| `build --release` | 47,1 → 34,0 | 33,0 | 13,0 → 1,82 | 2,47 |
| `natif`, LTO thin | 197,4 → 42,1 | 41,5 | 150,7 → 17,2 | 14,6 |

Premier build d'un worktree neuf : `hub` 27,5 → 0,18 s, grosse crate 72,9 → 4,6 s. Mémoire au plus haut : −2 % (`check` à froid de la grosse crate) à −82 % (`hub` après une modification).

**Ce que burst 11 perd** : un premier build en `--release`, 3 à 7 % (le graphe s'écrit) ; environ 3 % d'instructions après une modification en LTO, sans effet sur les secondes, dont l'essentiel vient d'une précaution sur les traits déjà allégée pour la suite (`e5593382`, `e64f109c`, `52b640d7`). `natif` perd 2,6 s de plus : le découpage en morceaux suit l'empreinte de la
crate, qui change avec chaque rustc, et la fonction modifiée y tombe dans un plus gros morceau. Une seule modification, ou un seul découpage, ne prouve donc rien (`essais/suite/modifs.py --tirage`). À faire : un découpage qui ne dépend pas de l'empreinte.

**Laissé de côté** : programmes d'une même commande compilés ensemble (repli silencieux sur `natif`), C des dépendances compilé à part (programmes faux trouvés en relecture), grappes de fonctions (−11 % d'instructions, aucune seconde).

## burst 10 (`uni-v10b`, 1er janvier 2027)
Ce qui change : files d'attente de Cargo (`5c2925d8`, `380bce0d`), unités de 150 000 au plus et leur rangement (`3dd91a5a`, `2c8dfdd6`), `mold` sans pages de 2 Mo (`a2eb794b`), nombre de fils exact (`0aeefd9f`), colonnes entières dans les positions (`7c39319a`), et les deux corrections ci-dessus.

**Vérifié sur la version exacte**, contre le rustc officiel : suites de la même source identiques à la version d'avant (`tests/ui` 22 109 passés et 22 connus, `incremental` 178 et 2, `mir-opt` 401 et 10, `run-make` 400 et 3) ; `faux` 160, `raccord` 95, `relier` 171, `coupure` 134, `corpus.py` en cinq modes, la suite de Cargo compilée et jouée par burst 10 (4 092 passés, 9 échecs qui viennent de l'essai ou sont connus), 240 programmes au hasard faits pour
piéger le générateur (`blocs.py`), 935 builds avec LTO sans un blocage. Essais réussis des bibliothèques publiques :

| | À froid | Après une modification | Officiel |
|---|---|---|---|
| 96 crates en développement | 13 377 | 13 378 | 13 377 |
| 96 crates en `--release`, sans LTO | 13 368 | 13 369 | 13 368 |
| 96 crates en `--release`, LTO thin | 13 319 | 13 319 | 13 108 (il plante sur `wide`) |
| 5 crates avec leurs options, développement et `--release` | 15 500 | 15 500 | 15 500 |
| `natif` | 186 | | 186 |

Taille de `natif` contre l'officiel : −0,7 % brut, +0,9 % sans symboles, +2,9 % compressé.

**Contre burst 9**, l'un après l'autre sur la même machine, chaude : grosse crate `test --no-run` 54,4 → 34,0 s à froid et 4,17 → 3,74 s après une modification ; `natif` 52,3 → 43,8 s et 22,0 → 15,6 s (271 → 208 G) ; `build` et `check` : pareil, à 3 % près en instructions.

**Défauts connus** : en `--release`, un fichier lu par `.incbin` ou `.include` dans de l'assembleur et réécrit entre deux builds laisse l'ancien contenu dans le programme (cache des unités, présent depuis burst 9, trouvé après la publication ; `CARGO_MODULE_CACHE=0` l'évite, corrigé dans `uni8` par `bfd62d59`) ; semis coupé ; un petit fichier de `target` perdu (disque plein, coupure de courant) puis une dépendance changée peuvent laisser l'ancien code dans un programme, remède `cargo clean` ; au-delà d'une centaine de types ou de fonctions `async` emboîtés, l'erreur de limite de récursion peut manquer ; pas de variables dans un
débogueur en développement. Les quatre premiers ont leur correction écrite, pour la version suivante.

## Ce que `uni-v9` corrige (1er janvier 2027)
`tests/ui` ne lance pas rustc comme Cargo. `essais/corpus/corpus.py` le fait : ses 20 366 fichiers compilés avec les options de Cargo, par notre chaîne et par l'officielle, messages et codes comparés, en `check`, `check` incrémental, `build`, `--release` et `test`. Défauts trouvés là et par la relecture, tous dans l'affichage des erreurs, aucun programme faux :
- **`cargo check` plantait** sur des erreurs courantes dans une `const fn` (« should never serialize an ErrorGuaranteed »), depuis `uni-v2` : les métadonnées étaient écrites avant que tous les corps soient contrôlés.
- Des erreurs manquaient après une erreur fatale, et des avertissements étaient retenus.
- En incrémental, certaines erreurs étaient affichées deux fois, depuis `uni-v3`.
- La note « encountered while instantiating » se perdait, et une constante fausse pouvait planter au lieu d'être signalée.
- À part cela : `#[inline(never)]` n'est plus recopié dans chaque unité en LTO (programmes plus petits), et `gdb` voit « optimized out » là où il montrait une valeur périmée.

Même source sans profil (`c42`) : toutes les suites ont les mêmes échecs connus que `c34`, et les cinq modes de `corpus.py` ne plantent nulle part ; il reste 31 à 64 messages différents par mode : noms de symboles et chemins de la bibliothèque standard, qui changent à chaque construction, et point d'entrée des erreurs de cycle ; plus un code de sortie différent, `large-byval-align`, une limite connue de Cranelift.

**La version exacte, vérifiée le 1er janvier** : `coupure` 134 cas, `semis` 64, `relier` 171, `raccord` 95, `magasin` 48, `faux` 160, `juste`, `calculs`, `jetons` 72, documentation, 36 builds de vrais commits rejoués, 40 comparés à froid : 0 échec. `corpus.py` en `check`, `check` incrémental, `build` et `--release` : les mêmes écarts que `c42`, aucun nouveau.
96 crates publiques en `--release`, contre l'officiel : 13 368 essais réussis des deux côtés sans LTO ; en LTO thin 13 319 contre 13 108, l'officiel plantant (SIGSEGV) sur `wide`, que `uni-v9` compile. `natif` : ses 187 essais comme l'officiel, à froid et après une modification.
Taille de `natif` sous Linux contre l'officiel : −2,4 % brut, −0,6 % sans symboles, +1,0 % compressé (`uni-v8` : +1,1, +1,9 et +3,3).

Contre le rustc de l'utilisateur, sur `ows`, 20 fils (`ensemble.py`). G : milliards d'instructions, tous les processus ensemble ; c'est le chiffre à comparer d'une version à l'autre, la charge des autres ne le change presque pas.

| | À froid | G | Après une modification | G |
|---|---|---|---|---|
| Grosse crate, `build` | 64,9 → 18,1 s | 1 094 → 528 | 7,24 → 2,24 s | 46,6 → 18,5 |
| `check` | 36,1 → 14,5 s | 628 → 402 | 4,71 → 1,70 s | 30,3 → 16,2 |
| `test --no-run` | 76,2 → 43,9 s | 1 709 → 761 | 8,95 → 2,90 s | 110,8 → 41,1 |
| `build --release`, sans LTO | 129,9 → 78,5 s | 4 237 → 3 300 | 89,8 → 20,6 s | 2 489 → 367 |
| `hub`, `build` | 25,3 → 9,0 s (`uni-v8` : 8,9) | 1 130 → 478 | 1,40 → 0,36 s | 23,6 → 2,33 |
| `check` | 14,3 → 6,2 s | 576 → 357 | 0,60 → 0,25 s | 5,1 → 1,44 |
| `test --no-run` | 30,9 → 13,2 s (au calme, deux passages : 14,2 et 12,2) | 1 685 → 639 | 4,59 → 0,46 s | 117 → 5,9 |
| `build --release`, sans LTO | 45,2 → 31,4 s | 3 495 → 2 488 | 12,04 → 2,36 s | 565 → 43,8 |
| `natif`, son programme principal, LTO thin | 184,7 → 47,4 s (médiane de 3, alternée avec `uni-v8` : 43,7) | 5 492 → 2 309 | 145,6 → 20,3 s (`uni-v8` : 22,0) | 2 033 → 271 |
| `natif`, tout l'espace de travail, LTO thin | 209,1 → 147,6 s | 8 491 → 5 802 | 160,3 → 104,9 s | 3 922 → 2 670 |

- `uni-v9` fait 1 à 2 % d'instructions de plus que `uni-v8` à froid, et autant après une modification.
- **Défaut de vitesse connu** : l'ordonnanceur de notre Cargo parcourt toute la file pour chaque crate qui attend, à chaque événement ; 46 G sur 380 dans un build complet de `hub`. Aucun effet sur le résultat. Corrigé pour burst 10.
- **Défauts connus, sans correctif dans burst 9** : du code décalé d'un multiple de 256 colonnes garde son ancienne position (l'officiel aussi) ; une erreur manque sur un tuple de vecteurs redimensionnables (instable, aarch64) ; un fichier remis avec une vieille date n'est pas recompilé (l'officiel aussi).

## Installer et mettre à jour
`install.sh`, à la racine, installe et met à jour pour qui n'a pas Software : il contrôle le système et l'archive (`.sha256` publié à côté), compile un petit programme, puis active burst. Avec `rustup`, burst devient la chaîne `burst`, par défaut ; sinon ce sont des liens dans `~/.local/bin`. `burst update` et `burst uninstall` font le reste.
Essayé dans des systèmes neufs (`essais/installe/`) : Ubuntu 24.04, Debian 13, Fedora, Arch, avec et sans `rustup` ; Debian 12 et Alpine refusés sans rien laisser.
Une version est une release GitHub, faite par `outils/burst/paquet.sh`. `burst on` active la chaîne par des liens dans `~/.local/bin`, `burst off` rend celle du système. Les liens passent par la version active : une mise à jour ou un retour en arrière est suivi sans rien refaire.
`outils/burst/essai.sh <ancienne> <nouvelle>` joue installation, mise à jour, retour, coupure et suppression dans un dossier personnel jetable, `sccache` allumé. L'essai avec le vrai installeur a montré que les liens ne suivaient pas la version quand le dossier de l'archive portait un numéro : il n'en porte plus.

## `uni-v8` (1er janvier 2027) : retirée, chiffres gardés pour comparer
Branche `v8` (`aaecf180`), PGO avec un profil pris le même jour sur `b33a6991`, ThinLTO et BOLT. Par-dessus `uni-v7` :
- **`--release` sans LTO** : cache des unités ([unites.md](unites.md)) et unités coupées en morceaux après ThinLTO ([morceaux.md](morceaux.md)) ; le cache sert aussi aux profils optimisés avec `incremental = true`.
- **`--release` avec LTO** (`57d53e49`, `f62f0d19`, `36be77a6`, `aaecf180`) : le programme compile aussi les fonctions que les statiques de ses dépendances appellent ; une crate y est découpée par module, comme quand elle est compilée seule ; noms courts pour ce que plusieurs modules partagent.
  Ce qui manque à une `.rlib` est noté dedans, avec une somme de contrôle : si cette liste manque ou est abîmée, la compilation s'arrête avec une erreur, même là où l'officiel réussirait.
- **État du frontal gardé sur le disque** : éteint, et à ne pas allumer ([image.md](image.md)).
- `cargo check` : stabilité, niveaux de lints et éléments atteignables ne sont plus refaits pour rien.
- Corrigés : places du jobserver perdues, `cargo build --timings` avec le magasin.

Vérifications de la même source sans profil (`c34`) : mêmes échecs que `c33` et `c32`, un par un. `tests/ui` 22 109 passés et 22 connus, sans optimisation 22 107 et 24 ; `incremental` 178 et 2 ; `mir-opt` 401 et 10 (numéros d'`impl`) ; `run-make` 400 et 3 ; Cargo 4 280 et 9 connus.
`coupure` 134 cas, `semis` 64, `relier` 171, `raccord` 95 deux fois, `faux` 160 sur 160, `calculs` 100 programmes, 96 builds de vrais commits rejoués (24 avec l'image) : 0 échec. LTO : 264 cas de `.rmeta` seule et de `.rlib` entière ou abîmée comparés à l'officiel, 252 cas d'erreurs,
`natif` identique à l'octet à un build à froid après deux modifications, pour Linux et WebAssembly.
Sur la chaîne exacte : `faux` 160 sur 160, `juste`, `calculs` 100 programmes, `coupure` 134, `semis` 64, `relier` 171, `raccord` 95, 72 builds interrompus, 36 builds de vrais commits rejoués, documentation, `clippy` et `rustfmt` comme `uni-v6` : 0 échec. `magasin` 47 sur 48 :
le 48e (`variable_image`) ne joue qu'avec `RUSTC_IMAGE`, corrigé dans `uni7` (`6b6bda21`). Installation essayée à blanc avec `bascule.sh`, puis retirée : rien n'a changé chez l'utilisateur.

Contre le rustc de l'utilisateur, sur `ows`, 20 fils, machine réservée, sans le magasin (`ensemble.py`, modification : médiane de 3, sauf `natif` : une seule, et grosse crate en `--release` : médiane de 2) :

| | À froid | CPU | Après une modification | CPU |
|---|---|---|---|---|
| Grosse crate, `build` | 66,8 → 18,8 s (÷ 3,6) | 213 → 122 s | 7,12 → 2,38 s (÷ 3,0) | 7,1 → 4,0 s |
| `check` | 36,5 → 14,5 s (÷ 2,5) | 122 → 88 s | 4,72 → 1,69 s (÷ 2,8) | 4,7 → 3,0 s |
| `test --no-run` | 77,1 → 44,5 s (÷ 1,7) | 302 → 162 s | 8,85 → 3,00 s (÷ 3,0) | 16,7 → 8,9 s |
| `build --release`, sans LTO | 122,2 → 74,3 s (÷ 1,6) | 780 → 721 s | 90,9 → 19,8 s (**÷ 4,6**) | 439 → 71 s |
| `hub`, `build` | 25,1 → 8,5 s (÷ 3,0) | 239 → 124 s | 1,22 → 0,36 s (÷ 3,4) | 1,9 → 0,6 s |
| `check` | 14,4 → 6,2 s (÷ 2,3) | 129 → 92 s | 0,60 → 0,24 s (÷ 2,5) | 0,9 → 0,3 s |
| `test --no-run` | 30,9 → 13,0 s (÷ 2,4) | 381 → 171 s | 4,59 → 0,51 s (**÷ 9**) | 10,4 → 1,9 s |
| `build --release`, sans LTO | 46,2 → 31,6 s (÷ 1,5) | 765 → 576 s | 11,91 → 2,36 s (**÷ 5,0**) | 113 → 7,5 s |
| `natif`, son programme principal, LTO thin | 189,5 → 42,4 s (**÷ 4,5**) | 1 129 → 543 s | 139,2 → 20,3 s (**÷ 6,9**) | 324 → 50 s |
| `natif`, tout l'espace de travail, LTO thin | 203,3 → 147,2 s (÷ 1,4) | 1 740 → 1 162 s | 154,6 → 100,9 s (÷ 1,5) | 683 → 493 s |

- **Par rapport à `uni-v7`**, le gain est en `--release` après une modification : `hub` 4,05 → 2,36 s ; le reste bouge peu (`check` de la grosse crate 1,93 → 1,69 s).
- **RAM de pointe de tout le build** (`pointe.py`) : grosse crate `build` à froid 3 480 → 2 789 Mo, `check` à froid 2 139 → 2 158 (pareil, au bruit près), après une modification 1 868 → 864 et 1 211 → 795 ; `hub` `build` à froid 1 748 → 1 393, `check` 1 412 → 1 274, après une modification 849 → 140 et 136 → 105.
- **Les programmes liés en LTO grossissent un peu** : `natif` sous Linux 36,99 → 37,40 Mo (+1,1 % ; +3,3 % sans symboles et compressé), WebAssembly +6,0 % compressé (gzip, version d'essai sans profil). Cause trouvée : des fonctions `#[inline(never)]` et du code de destruction recopiés dans chaque unité, 1 078 Ko en double
  au lieu de 172. Correction en cours. `uni-v8` n'a pas la bibliothèque standard de `wasm32-wasip1-threads` (`cibles.sh` l'ajoute).
- **96 crates publiques en `--release`**, chacune à froid, après une modification, puis avec l'officiel : 13 368 essais réussis des trois côtés, 0 écart. `time`, `tokio-util`, `regex`, `regex-automata` et `nom` repassées avec plus d'options : pareil. Six crates n'ont aucun essai qui tourne, même avec l'officiel. LTO thin sur ces crates : en cours.
- **`RUSTC_IMAGE` ne doit pas être allumé** : une relecture neuve a trouvé un programme faux sans message (un même fichier chargé par deux modules), une erreur acceptée à tort, trois plantages à la place d'une erreur et deux avertissements périmés. Sans l'image, le même cas passe : 40 builds comparés à froid, 0 écart.

## Prochaine version, en cours (branche `uni7`)
**Après `uni-v7`, la branche continue (`25a7e22f`, chaîne `c24`)** avec deux chantiers de plus, réunis et vérifiés le 1er janvier à 2 h :
- **`--release` sans LTO** ([unites.md](unites.md)) : 740 → 387 s d'attente sur 38 vrais commits. Une unité que notre lecteur de DWARF ne comprend pas repasse seule dans LLVM, sans message (`essais/release/pannes.py`, 102 cas, 0 écart avec l'officiel). La perte de vitesse de `ripgrep` est réglée (`491ef82f`) : une petite fonction partagée par deux modules réunis est recopiée pour chaque appelant avant l'optimisation ; `rg --json` −8 % d'instructions contre l'officiel, 23 crates à −0,8 % en moyenne, pire cas +1,9 %.
- **État du frontal gardé sur le disque** (`RUSTC_IMAGE=1`) : arrêté, reste éteint ([image.md](image.md)).
- **Le rustc construit par notre propre rustc** passe `tests/ui` à l'identique. Les constructions de travail s'en servent (`moins/conf.toml`) : après une fonction changée dans `rustc_middle`, 100 → 16 à 40 s ; `rustc_codegen_ssa`, 92 → 39 s. `final.sh` garde l'officiel.
- **Places du jobserver perdues, corrigé (`84f42de1`), présent dans `uni-v6` et `uni-v7`** : Cargo arrête parfois un rustc qui vient de démarrer. Celui-ci n'avait rien à rendre, puis prenait des places pendant ses cent dernières millisecondes et sortait avec : 3 `cargo check` en échec sur 100, sur une machine
  surchargée. Sans effet sur le programme ; visible seulement sous un `make`. Trois corrections à côté avant de tracer (`jetons_trace.py`, avec `strace`) : **quand un raté est rare, tracer d'abord**. 386 builds interrompus, 0 raté.
- **Dix échecs `mir-opt`, pas un** : dans l'ancien dossier de construction, neuf essais passaient grâce à des fichiers laissés par une version d'avant les numéros d'`impl`. Seul ce numéro change.
- Suites de `c24`, puis de `c25` (`491ef82f`) : les mêmes résultats que le tableau ci-dessous, et `coupure`, `semis`, `relier`, `raccord`, `rejeu` à 0 échec. Suite de Cargo : 4 283 passés, 9 échecs, dont 3 nouveaux sans conséquence (`binary_with_release`, trois fois : ils listent le dossier de construction, où il y a maintenant le cache des unités).

`uni-v6` plus ce qui suit, réuni au fur et à mesure et relu à chaque fois. **La réunion `83d35f83` (chaîne `c20`, branche `v7`) passe toutes les suites** (voir « Vérifications de la réunion ») ; `final.sh` en fait `uni-v7`, optimisée par profil. Les chiffres ci-dessous comparent deux
chaînes construites pareil, sans profil.

**Priorité, dite par l'utilisateur le 31 décembre au soir : la rapidité.** Les secondes d'attente passent avant le CPU, la RAM et le disque. La justesse ne se discute pas.

| | État | Gain |
|---|---|---|
| **Générateur x86-64 en une passe**, à la place de Cranelift pour plus de 99 % des fonctions (`rustc_codegen_cranelift/src/direct/`, 3 400 lignes) | réuni | à froid −19 à −20 % d'instructions, RAM de `hub` 2 500 → 2 050 Mo ; après une modification −15 % sur `hub`, −3 % sur la grosse crate |
| **Ordre de lancement de Cargo** ([precoce.md](precoce.md)) | réuni | grosse crate et dépendances 36,9 → 35,1 s sur 12 fils ; rien sur `hub` |
| **Code différé en `--release`** : les dépendances laissent leur code au programme final, qui n'en produit que ce qui sert | réuni, seulement avec LTO : les erreurs des fonctions jamais appelées s'affichent comme avant | `natif` à froid : Linux 295 → 138 s, WebAssembly 125 → 58 s ; après une modification 167 → 39 s et 93 → 28 s. Même vitesse du programme (+0,2 % d'instructions). Sans LTO : 6 % seulement, donc éteint |
| **Numéros des `impl`** (branche `numeros-impl`, `rustc_resolve/src/content.rs`, `ty/trait_def.rs`) : le numéro d'un `impl`, d'un `use` ou d'un `const _` vient de son contenu et non de son rang ; les `impl` d'un type se cherchent par type | réuni | grosse crate, un `impl` ajouté : `check` 94 → 25 G, `build` 132 → 39 G (29 → 9,5 s), essais 304 → 90 G (48 → 9,7 s) ; `derive` ajouté : pareil. À froid : +0,2 à +0,3 % |
| **Quatre PR récentes de rustc** ([regard.md](regard.md)) | réuni | RAM moyenne par rustc −4 à −5 % à froid ; grosse crate après une modification −5 % d'instructions |
| **Emprunts et types** : preuves évidentes répondues sans contexte complet (`traits/{shortcuts,listed_impls}.rs`, `type_op/direct.rs`) | réuni | à froid, `check` −6,5 % d'instructions et `build` −4,3 % ; presque rien après une modification |
| **Métadonnées et graphe repris d'un build à l'autre** (branche `meta-inc`, `rmeta/encoder/parts.rs`) | réuni | grosse crate, une ligne de plus : 4,76 → 3,45 s, 42,8 → 28,2 G ; `check` 4,07 → 2,65 s. Rien de moins bon à froid ; 35 à 52 Mo de plus pour un `check` où seules des lignes vides ont changé |
| **État du frontal gardé sur le disque** ([image.md](image.md), branche `image-corps`) | arrêté, éteint | juste d'après nos essais, mais environ 21 Go écrits en plus pour 200 builds (19 sans image), pour 8 à 47 s gagnées, et +29 % de RAM au pic dans le `build` qui la prend |

### Vérifications de la réunion (`c20`, 31 décembre, 23 h)
| Suite | Résultat |
|---|---|
| `tests/ui` | 22 109 passés, 22 échecs : 20 où seul le numéro d'un `impl` ou d'un `extern` change, `large-byval-align` et `nofile-limit` connus |
| `tests/ui` sans optimisation | 22 107 passés, 24 échecs : les mêmes, `float-struct` et `huge-stacks`, limites connues de Cranelift |
| `tests/incremental` | 178 passés, 2 échecs : `function_interfaces` connu ; `inherent_impls`, un `impl` refait par prudence quand son type change |
| `tests/mir-opt`, `tests/run-make` | 410 passés, 1 échec dont l'attendu contient un numéro ; 400 passés et les 3 échecs connus |
| Suite de Cargo | 4 286 passés, 6 échecs : 5 connus et un dû au nom du dossier `build-m` |
| `coupure`, `semis`, `relier` | 134, 64 et 171 cas, 0 échec ; 10 519 programmes comparés à celui de l'éditeur de liens dans `relier` |
| Correcteur de liens, `raccord.py` | 95 cas, avec et sans semis, 0 échec ; avant la réunion, 775 modifications au hasard sur `hub` et la grosse crate, 0 écart |
| `--release` avec LTO (même réunion sans le correcteur, `fe5911a7`) | 252 cas d'erreurs identiques à l'officiel ; `tokei`, `starship`, `bat`, `typos`, `jaq`, `ripgrep` liés et lancés en LTO thin et complet |
| `faux`, `juste`, `calculs --direct`, `jetons` | 160 sur 160 ; bon ; 100 programmes au hasard, 0 écart ; 0 raté |
| `rejeu` | `ripgrep`, `just`, `regex` : 24 vrais commits, 72 builds contrôlés, 0 erreur |

Reste à faire sur `uni-v7` : essais de documentation (pas de `rustdoc` dans ces chaînes), 96 crates publiques en `--release`, secondes au calme.

**Un défaut trouvé et corrigé, présent depuis `uni-v3`** : pour l'assembleur global, Cranelift lance un second rustc, qui héritait de `RUSTC_INTERFACE_USES` et écrasait la liste de ce que la crate utilise par une liste vide. Cargo pouvait alors croire à tort que
cette crate n'avait pas à être recompilée. Seulement sans optimisation, et dans une crate qui a de l'assembleur.

**Les quatre premiers réunis (`c15`) contre `uni` (`c0`)**, construites pareil, sans PGO ni BOLT, 8 fils, `outils/ensemble.py` ; un autre agent travaillait à côté, donc les instructions comptent plus que les secondes :

| | À froid | Après une modification |
|---|---|---|
| Grosse crate et ses dépendances, `build` | 976 → 759 G (−22 %), 48,4 → 41,9 s | 45,8 → 29,3 G (**−36 %**), 6,07 → 4,26 s |
| `hub`, `build` | 865 → 678 G (−22 %), 26,0 → 23,4 s | 11,8 → 9,5 G (−19 %), 0,83 → 0,69 s |
| `hub`, `check` | 575 → 507 G (−12 %), 20,0 → 19,3 s | 2,37 → 1,99 G (−16 %), 0,45 → 0,41 s |

- **Le frontal gardé en mémoire marche** (branche `resident`) : un serveur garde la crate lue, résolue et abaissée, un `fork()` par build ne refait que les corps modifiés. Grosse crate, une ligne de plus : 4,18 → 2,91 s ; lignes vides : 2,57 → 1,15 s ;
  `check` : 3,46 → 2,19 s. Il garde 575 Mo entre deux builds. L'utilisateur préfère le disque : on cherche à figer cet état dans un fichier relu par `mmap`.
- **Correcteur de liens, réuni** (`rustc_codegen_ssa/src/back/raccord/`, [essais/raccord/LISEZMOI.md](../essais/raccord/LISEZMOI.md)) : après une petite modification sans optimisation, écrit seulement ce qui a changé dans le programme déjà lié. `hub`, machine calme : une constante 0,80 → 0,47 s, modifications mêlées
  0,99 → 0,74 s, `cargo test --no-run` 4,1 → 1,1 s. 63 → 11 Go écrits par journée de 200 builds, 56 Mo gardés (290 avec les essais), 1 à 7,5 Mo de plus par programme. Premier build inchangé. Au moindre doute, lien ordinaire. `CARGO_RACCORD=0` le coupe, `CARGO_RACCORD_LOG=<fichier>` dit ce qu'il fait.
- **Partager le frontal entre `check`, `build` et `test`** ne rapporterait que 9 à 24 % d'un enchaînement, au mieux ([partage.md](partage.md)). Trouvé en route et réuni : une ligne ajoutée au-dessus d'un `#[test]` faisait recollecter toute la crate (essais de la grosse crate, après une ligne : 6,6 → 5,6 s).
- **`--release` sans LTO** n'avait jamais été mesuré : sur `hub`, après une modification, 22,4 → 7,3 s avec `uni-v6` (÷ 3), grâce à la coupure ; à froid 103 → environ 78 s. C'est le prochain gros sujet : un programme à publier se compile bien plus souvent sans LTO qu'avec.
- **Les corps à la demande sont arrêtés** (branche `regard`, [regard.md](regard.md)) : ne pas lire les fonctions de dépendances que personne ne demande. Juste, et rapide à froid : `hub` en `--release` sans LTO 98,3 → 84,3 s sur 5 fils (−14 %), CPU −14 %, RAM −2 %.
  Mais ce build-là ne fait que 8 % de l'usage en `--release` sans LTO, soit environ 1 % à gagner, et le premier appel d'une fonction jamais demandée recompile la crate et tout ce qui en dépend : 19 à 50 s mesurées, sur 3 commits de `hub` sur 25.
  83 % de ce temps passe dans des builds qui ne recompilent aucune dépendance : c'est là qu'il faut chercher.
- **L'interface précoce est écartée** : commencer une crate avant la fin de celles dont elle dépend échange de la RAM contre du temps.
- **Un essai peut éviter le code qu'il croit tester.** Une seule opération que le générateur ne connaît pas renvoie toute la fonction à Cranelift : 331 fonctions tirées au hasard sur 360 l'évitaient, et toutes les constantes étaient cachées par `black_box`.
  `let a = (5 == 5) as i32;` faisait planter rustc malgré 22 127 essais passés ; trouvé en relisant. `calculs.py --direct` vise maintenant ce code et compte ce qui lui échappe : 300 programmes, 3 600 fonctions, toutes par le générateur, 0 écart.

- **`essai/rejeu.py` : du vrai code qui change.** Rejoue les derniers commits d'un projet public dans un même dossier incrémental, avec `-Zincremental-verify-ich`, et compare régulièrement à un build à froid (messages, résultat des essais du projet).
  `ripgrep`, `just`, `regex` : 42 commits, 126 builds contrôlés, 740 127 morceaux de métadonnées repris, 0 erreur. `fd` ne compte pas : aucun morceau repris, et ses essais n'ont pas tourné.
- **Un défaut trouvé en réunissant** : le premier build d'un worktree neuf reprend les fichiers incrémentaux de son voisin, et le `.rmeta` gardait, dans des octets où rien ne mène, le chemin du voisin (`semis.py`, 52 cas sur 61). Corrigé : rien n'est repris d'un autre dossier. 61 sur 61.

- **Raccourcis des emprunts et types** : avec `RUSTC_CHECK_SHORTCUTS=1`, chaque réponse rapide est comparée au calcul complet. Sur la version réunie : 52,6 millions de comparaisons en rejouant 21 vrais commits, 8,5 millions dans `tests/ui`, 0 désaccord. Ce mode est très lent sur les expressions
  imbriquées par milliers (`expr-stack-overflow.rs`) ; en usage normal le temps reste proportionnel.
- **Tests officiels sur la réunion des quatre premiers chantiers** (`c15`) : `tests/ui` 22 129 passés et 2 échecs connus ; sans optimisation, 4 échecs connus. `coupure` 134 cas, `semis` 61, `faux` 160 sur 160. `relier` : 169 cas, 0 échec, sur la version juste avant (`c14`, sans les emprunts et types).

### Deux défauts de `cargo check` dans `uni-v6`, corrigés dans `uni7`
Une crate y démarre dès les métadonnées de ses dépendances, donc parfois avant que l'une d'elles se révèle fausse.
- Les messages des crates suivantes sortaient après l'erreur. Le Cargo officiel ne les aurait pas lancées. Elles se taisent maintenant, et la commande suivante affiche ce qu'elles avaient à dire.
- Cargo attendait la fin de ces crates : avec une petite crate fausse devant une grosse, la main était rendue après 6 à 7 s au lieu de 0,5 s. Leur rustc est maintenant interrompu, et rend d'abord ses jetons : 0,23 s. Vrai aussi avec `--keep-going`, que rust-analyzer utilise, et sous un `make`.
- Vérifié sur `c12`, qui réunit le générateur, l'ordre de lancement et ces corrections : messages identiques à l'officiel dans 4 modes ; `essais/jetons.py`, 10 builds, tous les jetons rendus ; `coupure` 87 cas, `faux` 160 sur 160, 80 constructions sans plantage.
  Suite de Cargo : 4 278 passés et 6 échecs, les 5 déjà connus et un qui vient du nom du dossier de construction (`build-m`). `tests/ui` n'a pas encore été relancé sur cette réunion.

## `uni-v7` (1er janvier 2027, 1 h) : remplacée par `uni-v8`, jamais installée
Branche `v7` (`2df4162f`), PGO avec un profil neuf, ThinLTO et BOLT. Proposée à l'utilisateur, jamais installée. **Deux défauts trouvés depuis** : `cargo build --timings` peut planter au premier build, quand le magasin relance un script de construction comme témoin (`7c0115b8` ; `CARGO_MAGASIN=0` l'évite), et les places du jobserver perdues (`84f42de1`). Sur la chaîne exacte : `faux` 160 sur 160, `juste`, `coupure` 134, `relier` 171, `semis` 64, `raccord` 95, 36 builds de vrais commits, 100 programmes au hasard, 861 essais de documentation,
`clippy` et `rustfmt` comme `uni-v6` : 0 échec. Suites officielles et suite de Cargo sur la même source sans profil. 96 crates publiques en `--release` (13 367 essais), 0 régression.

Contre le rustc de l'utilisateur, sur `ows`, 20 fils, machine calme, sans le magasin (`ensemble.py`, modification : médiane de 3) :

| | À froid | CPU | Après une modification | CPU |
|---|---|---|---|---|
| Grosse crate, `build` | 66,5 → 18,7 s (÷ 3,6) | 218 → 123 s | 7,02 → 2,31 s (÷ 3,0) | 7,0 → 3,8 s |
| `check` | 36,2 → 14,9 s (÷ 2,4) | 127 → 89 s | 4,74 → 1,93 s (÷ 2,5) | 4,7 → 3,0 s |
| `test --no-run` | 78,3 → 44,1 s (÷ 1,8) | 307 → 164 s | 8,98 → 2,97 s (÷ 3,0) | 16,7 → 8,6 s |
| `hub`, `build` | 26,7 → 9,3 s (÷ 2,9) | 260 → 133 s | 1,21 → 0,37 s (÷ 3,3) | 1,9 → 0,6 s |
| `check` | 15,1 → 6,7 s (÷ 2,3) | 135 → 95 s | 0,60 → 0,24 s (÷ 2,5) | 0,9 → 0,3 s |
| `test --no-run` | 31,3 → 13,0 s (÷ 2,4) | 397 → 169 s | 10,33 → 2,73 s (÷ 3,8) | 10,5 → 1,8 s |
| `build --release`, sans LTO | 45,1 → 31,9 s (÷ 1,4) | 773 → 562 s | 12,24 → 4,05 s (÷ 3,0) | 115 → 34 s |
| `natif`, tout l'espace de travail, `build --release` avec LTO | 205,8 → 151,5 s (÷ 1,4) | 1 762 → 1 180 s | 156,3 → 103,1 s (÷ 1,5) | 691 → 498 s |

- **Avec LTO, le gain dépend du nombre de programmes** : le code différé s'éteint au-delà de 3, et `natif` en entier en a plus. **Son programme principal seul : 202,9 → 45,9 s à froid (÷ 4,4), 167,5 → 23,3 s après une modification (÷ 7,2)**, CPU 1 176 → 567 s et 370 → 87 s.
- **RAM de pointe de tout le build** (`pointe.py`) : grosse crate `build` à froid 3 478 → 2 759 Mo, après une modification 1 868 → 864 Mo, `check` après une modification 1 210 → 788 Mo ; `hub` `build` à froid 1 833 → 1 368 Mo, après une modification 891 → 143 Mo, `check` à froid 1 432 → 1 262 Mo.
  Un seul cas ne baisse pas : `check` à froid de la grosse crate, 2 137 → 2 151 Mo.
- **Point faible** : à froid, les petits programmes en LTO thin n'y gagnent rien (`tokei` 20,8 → 23,0 s contre `uni-v6`, et +5,5 % d'instructions à l'exécution). En cours.

## Mesures de `uni-v6`, contre le rustc de l'utilisateur
Sur `ows`, 31 décembre vers 1 h, en alternance, avec un fil d'un autre programme à côté. Tous les processus du build, liens compris. Meilleur de 2 passages (6 pour les modifications).

| | Temps | CPU | Instructions | RAM de pointe |
|---|---|---|---|---|
| Grosse crate et ses dépendances, à froid | 78,2 → 25,3 s (÷ 3,1) | 254 → 186 s | 1 094 → 703 G | 3 487 → 3 315 Mo |
| après une modification | 8,0 → 4,2 s (÷ 1,9) | 8,0 → 6,5 s | 47 → 37 G | 1 850 → 1 225 Mo |
| `check` à froid | 42,8 → 20,9 s (÷ 2,0) | 147 → 122 s | 628 → 449 G | 2 119 → **2 292 Mo** |
| `check` après une modification | 5,4 → 3,5 s (÷ 1,6) | 5,3 → 4,6 s | 30 → 25 G | 1 205 → 1 017 Mo |
| `hub`, 300 crates, à froid | 28,4 → 11,8 s (÷ 2,4) | 262 → 169 s | 1 130 → 623 G | 1 687 → 1 433 Mo |
| après une modification | 1,32 → 0,68 s (÷ 1,9) | 2,0 → 0,7 s | 24 → 11 G | 777 → 239 Mo |
| `check` à froid | 16,8 → 8,2 s (÷ 2,0) | 138 → 114 s | 576 → 409 G | 1 357 → 1 271 Mo |
| `check` après une modification | 0,66 → 0,30 s (÷ 2,2) | 1,0 → 0,3 s | 5,1 → 1,8 G | 126 → 100 Mo |

- rustc seul sur la grosse crate (`minc2.py`) : une ligne de plus 14,8 → 3,6 s (**÷ 4,1**), une constante 7,9 → 3,2 s (÷ 2,5).
- Sur `archlinux`, 12 fils tous occupés, le gain à froid est plus faible : `hub` 38,8 → 22 s (÷ 1,8), la grosse crate 70,7 → 35,0 s (÷ 2,0).
- `uni-v3` donne les mêmes chiffres : les corrections de Cranelift n'ont rien coûté, et demandent même 11 % d'instructions de moins après une modification de `hub`.

## Versions à publier (`--release`) : presque aucun gain
Première application construite puis mise en ligne avec `uni-v6`, le 31 décembre (`natif`, egui, `lto = "thin"`, une unité par crate). Contre le rustc officiel de `rustup`, à froid, sans sccache, un seul passage de chaque, un entraînement à côté :

| | Temps | CPU | RAM, somme des processus |
|---|---|---|---|
| Linux et Windows | 346 → 300 s (÷ 1,15) | 1 620 → 1 555 s | 11,2 → 6,5 Go |
| WebAssembly | 89 → **91 s** | 212 → **244 s** | 2,9 → 2,9 Go |

- LLVM fait presque tout ce travail et nous n'y avons pas touché. Les 15 % de CPU en plus en WebAssembly ne sont pas expliqués.
- Vérifié avant l'envoi : 87 écrans au format téléphone et 87 au format ordinateur comparés triangle par triangle à la version officielle, aucun écart propre à `uni-v6` ; même nombre d'instructions par image ; les essais de l'application donnent les mêmes résultats avec les deux compilateurs.
- `outils/cibles.sh <nom>` ajoute à une chaîne la bibliothèque standard de `wasm32-wasip1-threads` et de `x86_64-pc-windows-gnu`. Il faut aussi y copier `rust-lld` et le `libunwind.a` de `rustup`.

## Mesures d'avant, avec `uni-v2` et `uni-v3`
Sur `ows` (8 cœurs rapides et 12 lents). Les temps varient de 5 à 10 % d'un passage à l'autre, et la fréquence du processeur de 20 % dans la journée : les deux chaînes sont mesurées l'une après l'autre.

| Grosse crate de 106 000 lignes, rustc seul | Temps | CPU | Instructions | RAM |
|---|---|---|---|---|
| à froid | 67,0 → 17,8 s (**÷ 3,8**) | 96 → 59 s | 479 → 265 G | 3 419 → 3 272 Mo |
| **une ligne de plus** | 14,4 → 3,6 s (**÷ 4,0**) | 17,1 → 6,3 s | 99 → 28 G | 2 526 → 1 111 Mo |
| une constante | 7,8 → 3,2 s (÷ 2,4) | 7,9 → 5,5 s | 41 → 23 G | 1 794 → 1 038 Mo |
| un appel générique de plus | 17,7 → 6,1 s (÷ 2,9) | 26,6 → 14,6 s | 145 → 69 G | 2 775 → 1 999 Mo |
| rien (lignes vides) | 6,4 → 2,4 s (÷ 2,7) | 6,4 → 3,8 s | 37 → 18 G | 1 687 → 761 Mo |
| `check` à froid | 45,2 → 12,6 s (÷ 3,6) | 44 → 30 s | 167 → 120 G | 2 070 → **2 160 Mo** |
| `check`, une ligne de plus | 9,8 → 3,0 s (÷ 3,3) | 9,8 → 4,1 s | 51 → 19 G | 1 471 → 907 Mo |

| `hub`, 300 crates, tous les processus | Temps | CPU | RAM de pointe |
|---|---|---|---|
| build à froid | 33,6 → 12,6 s (÷ 2,7) | 305 → 190 s | 1 755 → 1 470 Mo |
| après une modification | 1,35 → 0,74 s (÷ 1,8) | 2,1 → 0,8 s | 890 → 330 Mo |
| `check` à froid | 17,9 → 8,9 s (÷ 2,0) | 154 → 119 s | 1 400 → 1 290 Mo |
| `check` après une modification | 0,70 → 0,31 s (÷ 2,3) | 1,0 → 0,3 s | 130 → 98 Mo |

Un second projet, dont une partie en natif, qui occupe tous les cœurs : 154 → 107 s à froid (÷ 1,4), 8 125 → 6 707 Mo.

**Avec la configuration de l'utilisateur** (sccache et mold, `reel.py`), sur `hub` :

| | Aujourd'hui | `uni-v3` |
|---|---|---|
| dossier neuf, caches vides | 32,6 s | 14,7 s (÷ 2,2) |
| **autre dossier, caches pleins** | 21,1 s | 4,0 s (**÷ 5,3**) |
| après une modification | 1,32 s | 0,73 s (÷ 1,8) |
| `check` après une modification | 0,67 s | 0,26 s (÷ 2,6) |
| premier build d'un worktree git neuf (un passage, machine chargée) | 49 s | 0,24 s |

- La RAM de pointe est celle de `pointe.py` (100 fois par seconde), en moyenne sur 2 passages qui varient de 5 à 9 %. `bench.py`, dix fois moins fin, se trompait de 17 %.
- jemalloc ouvre jusqu'à 80 réserves de mémoire. Limité à 2 (`narenas:2`, dans `final.sh` et `x.sh`), une grosse dépendance passe de 3,5 à 2,1 Go sans être plus lente.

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

Combien de fils, sans rien régler (`RUSTC_JOBS_FRONTEND=n` force) :
- 6 pour le premier build incrémental d'une crate, 4 pour `check` et pour recompiler une grosse crate (graphe de plus de 32 Mo), un seul sinon ;
- pour les dépendances, c'est Cargo qui choisit : 6 fils pour celles que tout le reste attend, celles dont la chaîne d'attente fait au moins la moitié de la plus longue. Il leur garde un quart des places. Sinon
  elles compilaient sur un seul cœur au milieu de vingt autres : `syn` mettait 4 s au lieu de 0,65. C'est aussi ce qui fait baisser la RAM à froid.

Ce que font les aides, dans l'ordre :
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
| `tests/ui` **sans optimisation**, donc par Cranelift | **`uni-v6`** | 22 127 passés, 4 échecs : trois programmes extrêmes (voir les limites), et `E0152`, où l'essai ne reconnaît pas le dossier de la chaîne |
| `tests/ui` | **`uni-v6`** | 22 129 passés, les 2 échecs connus (`large-byval-align`, `E0152`) |
| `tests/run-make` | **`uni-v6`** | 398 passés, 7 échecs. Le rustc officiel échoue à 4 d'entre eux dans le même banc. Restent `notify-all-emit-artifacts` (noms de fichiers), `repr128-dwarf` et `split-debuginfo` (`unpacked`) |
| `tests/incremental`, `codegen-units`, `mir-opt` | **`uni-v6`** | 636 passés, 1 échec attendu (`function_interfaces.rs`) |
| Suite de Cargo | `w15` | 4 278 passés, 5 échecs connus |
| Essais unitaires de rustc | `w15` | 305 passés |
| 1 fil contre 4 (`essais/fils/fils.py`) | `w8`, `w15` | 18 261 puis 9 117 programmes, **0 différence**, messages et octets |
| Toutes les crates d'un vrai projet, 1 fil contre 6 (`essais/fils/projet.py`) | `w5`, `w8` | build : 1 462 fichiers identiques sur 1 473, les 11 autres changent aussi avec un seul fil. `check` : 512 sur 512, et 592 sur 592 |
| Grosse crate après 6 modifications contre un build à froid (`valide.sh`) | `w1` | 0 objet différent sur 199. Cette ligne disait « métadonnées comprises » : c'était faux, `valide.sh` ne les comparait pas. Leurs octets diffèrent d'un build à froid depuis `w1`, leur contenu relu est le même |
| Code qui bouge (`essais/positions`) | `w15` | 518 modifications, faites puis défaites : 0 différence, débogage compris |
| `coupure.py`, `semis.py`, `relier.py` | **`uni-v6`** | 87, 61 et 122 cas, 0 échec. Un cas de semis échouait au hasard : `gdb` et le programme écrivent en même temps, avec le rustc officiel aussi. L'essai trie maintenant ces lignes |
| `magasin.py` | `w15` | 46 cas, 0 échec |
| Plantages et blocages (`martele.sh`, `essais/fils/plante.sh`) | **`uni-v6`** | 340 constructions à froid du petit espace de travail, 20 `check` et 15 builds à froid de la grosse crate : aucun |
| Clippy et rustdoc sur `hub` (`essais/outils-reels.py`) | `uni-v2` | mêmes messages ; 1 517 pages identiques sur 1 522, les autres citent la version ou l'ordre des crates |

## Cranelift comparé à LLVM (30 décembre, soir)
**Jusque-là, Cranelift n'était presque pas vérifié** : `tests/ui` compile les programmes qu'il exécute avec `-O`, donc avec LLVM. Lancé avec `--set rust.optimize-tests=false`, il a montré 22 échecs jamais vus. Et des programmes
tirés au hasard ont trouvé des programmes **faux**, présents dans toutes les versions d'avant `w12`, `uni-v3` comprise :

| Défaut, corrigé | Effet |
|---|---|
| Un `i128` ou `u128` passé quand il ne reste qu'un registre | arguments suivants faux, en C **et en Rust**, entre le code et la bibliothèque standard |
| Une structure alignée sur 16 octets passée au C par valeur | arguments faux |
| `match` sur un `u128` avec des valeurs voisines entre 2^63 et 2^64 (Cranelift 0.135, corrigé dans la 0.139) | mauvaise branche ; une énumération valide refusée |
| `_mm256_permutevar8x32_epi32` avec un indice au-dessus de 7 | plantage |
| `_addcarry_u32/u64`, `_subborrow…` avec une retenue autre que 0 ou 1, `_mm_min_ps` et `_mm_max_ps` avec NaN ou −0.0 | résultat faux |
| `_mm_cmp_ps` toujours vrai ou faux, `_mm_cmpestrm/i` avec une constante au-dessus de 127 | le compilateur plantait |
| `pthread_exit` à travers une fonction qui ne se déroule pas | le programme continuait |
| Position d'un appel en chaîne dans une trace | début de la chaîne au lieu de la méthode |
| `RUSTC_DEV_BACKEND` changé entre deux builds | rien n'était recompilé |

Les constantes sont maintenant partagées dans tout le module et chaque donnée a sa section, comme avec LLVM : programmes 8 % plus petits, et 10 % d'instructions en moins après une modification de `hub`.

Les essais qui comparent les deux moteurs, à repasser après tout changement de Cranelift :

| Essai | Ce qu'il compare | Résultat (`w14`, `w15`) |
|---|---|---|
| `essais/abi/abi.py` | fonctions C appelées par Rust et l'inverse, variadiques comprises | 32 000 fonctions, 0 écart (`w11` : 36 programmes faux sur 40) |
| `essais/abi/melange.py` | une crate de LLVM et une de Cranelift s'appellent en Rust | 32 000 fonctions, 0 écart (`w11` : 40 programmes faux sur 100) |
| `essais/abi/calculs.py --traces` | sorties, paniques et traces de programmes entiers | 1 500 programmes, 0 écart |
| `essais/abi/simd.py` | les 863 fonctions de `std::arch` que ce processeur sait exécuter, dont 682 passent par Cranelift | 0 écart, au signe près des NaN, que Rust ne garantit pas |
| `essais/bibliotheques/biblio.sh` | `coretests` et `alloctests` sans optimisation | 3 405 et 2 388 passés, 0 échec ; 6 essais à longueur maximale sautés, ils n'avaient pas fini après 9 minutes |
| `essais/bibliotheques/crates.py` | les essais de 96 crates connues ; 11 ne se compilent pas, avec LLVM non plus | 85 crates, 13 375 essais passés, 0 échec propre à Cranelift |
| `tests/ui` sans optimisation | | 22 127 passés, 4 échecs expliqués plus bas |
| `tests/run-make` | | 401 passés, 3 échecs : noms de fichiers de `--emit`, énumérateurs sur 128 bits absents du débogage, `split-debuginfo=unpacked` |

## Bugs trouvés aujourd'hui dans le frontal spéculatif, tous corrigés
Aucun n'a été installé chez l'utilisateur. Ils disent où regarder la prochaine fois.
- **Blocage** : des aides attendaient sur un verrou en gardant leur jeton de travail, dont une autre avait besoin. Une aide n'attend jamais autrement que par `while_blocked` ou une requête.
- **Attribut collé au mauvais élément** : les attributs en cours de lecture sont gardés par le fil. Une aide qui abandonnait les laissait à l'élément suivant. Tout état propre à un fil doit être remis à zéro quand on abandonne.
- **Mémoire lue après avoir été libérée** : la dernière aide libérait l'analyse des noms, puis y touchait encore.
- **Octets différents d'une fois à l'autre** : les expansions de `?`, `for` et `await` étaient numérotées dans l'ordre des fils.

## Limites connues
- **Un débogueur ne voit pas les variables** du code fait par Cranelift, seulement les fonctions et les lignes. `RUSTC_DEV_BACKEND=llvm cargo build` les rend, et recompile ce qu'il faut. Dans une trace, les fonctions internes de
  `std` fondues dans une autre manquent.
- Trois programmes extrêmes sont refusés, avec un message qui dit d'utiliser LLVM ou ce qui est trop grand : une structure alignée sur 32 octets ou plus passée au C par valeur, et plus de 2 Go de variables dans une fonction.
- Un script de construction qui lit sans le dire un fichier du projet, ou une macro qui parcourt tout l'environnement, peut donner un résultat périmé au magasin ou au semis.
- Un `.rmeta` incrémental peut garder l'ancienne empreinte d'un fichier source quand seule sa fin a changé. Le rustc officiel fait pareil, plus souvent.
- Après une modification, une même chaîne de texte peut se trouver deux fois dans un programme. Il se comporte pareil.
- `check` à froid d'une grosse crate : 8 % de RAM en plus.

## À faire ensuite
L'utilisateur veut des réécritures plus profondes (31 décembre). Les chantiers en cours sont en haut, dans « Prochaine version ». Trois pistes de plus sont explorées depuis le 31 décembre à 15 h : un lien incrémental, le travail partagé entre `check`, `build` et `test`, et un regard neuf sur le build à froid. Ensuite :
1. Réunir ce qui tient dans `uni7`, refaire le profil (le nouveau générateur n'y est pas), reconstruire et **tout revérifier**, puis proposer l'installation à l'utilisateur.
2. Les étapes encore sur un seul fil : expansion des macros (0,7 s), résolution des noms (0,35 s), parcours de l'arbre (0,25 s).
3. Faire baisser la RAM de `check` à froid (8 % de trop sur la grosse crate). Un ordonnanceur qui connaît la RAM de chaque crate ferait baisser la pointe de `hub` de 15 %, au simulateur.
4. Après une modification de `hub`, `mold` fait environ 60 % des instructions. Ne garder que les tables de lignes pour le code de développement en enlèverait 15 %, mais `gdb` perdrait les variables statiques et la valeur rendue par `finish`.
5. L'évaluation des constantes, 3,5 % du build de `hub`.

## Mesurer et chercher
- `perf-fleet.sh <chaîne> <modif>` puis `frise.py` : ce que fait le fil principal, dixième de seconde par dixième, et si les autres travaillent. `fonctions.py <début> <fin>` détaille un moment. C'est ce qui a trouvé presque tous les gains du jour.
- `charge.py <config> <projet>` : à froid, les cœurs occupés et les crates en cours à chaque seconde.
- `abandons.sh <modif>` : pourquoi les aides abandonnent. `essais/fils/ecart.py <chaîne> <programme>` : seulement les lignes de messages qui changent.
- Toujours alterner les deux chaînes : la fréquence du processeur a varié de 20 % dans l'après-midi.

## Écarté
- Nightly 1.103 : refuse `asn1-rs` 0.6.2. Serveur `rustc` persistant : un démarrage ne coûte que 9 ms. `hint-mostly-unused` : aucun gain avec Cranelift.
- Le frontal à plusieurs fils du rustc officiel : la même commande ne donne pas toujours les mêmes octets.
- mimalloc : moins d'instructions, mais plus de RAM. glibc au lieu de jemalloc : 8 % de RAM en moins, 34 % de CPU en plus. Voir [pgo.md](pgo.md).
- Débogage réduit des dépendances, macros optimisées, écriture anticipée des bibliothèques : aucun gain mesuré.
