# Où en est le travail (29 décembre 2026, 15 h 45)

Premier jour, arrêté par l'utilisateur : trop de calcul sur ses machines en journée. **La cible (÷ 4) n'est pas atteinte, et rien n'est installé chez lui.**

## En bref
- La branche `rapide` (18fb408, chaîne `tc/h4`) se construit et passe `juste.sh` (11 sur 11) et `faux.sh` (160 sur 160).
- Trois autres branches sont avancées mais **pas intégrées** : `incremental`, `coupure`, `final` (PGO et BOLT).
- Aucun chiffre de temps propre : toutes les machines étaient chargées. `h4` n'a jamais été mesurée.

| Branche | Base | État | Note |
|---|---|---|---|
| `rapide` | 1.100.1 d'origine | saine, à mesurer | ce fichier |
| `incremental` | `rapide` à df6faae | 6 correctifs, compilés ensemble ; −35 % d'instructions pour une constante changée ; **il manque l'essai « incrémental = à froid »** | [incremental.md](incremental.md) |
| `coupure` | `rapide` à 18fb408 | 87 cas sur 87 ; dernier correctif jamais testé ; suites officielles jamais passées | [coupure.md](coupure.md) |
| `final` | `rapide` à 18fb408 | script complet, seule la 1re étape a tourné | [pgo.md](pgo.md) |

## Ce que fait `rapide`
1. **Backend hybride** (`rustc_interface/src/hybrid.rs`) : sans optimisation, Cranelift ; LLVM pour toute la crate, dans le même processus, si elle utilise une
   intrinsèque vectorielle inconnue de Cranelift, de l'assembleur ou une fonction variadique. Paniques activées dans Cranelift (désactivées dans la version
   livrée par Rust). `RUSTC_DEV_BACKEND=llvm` revient à LLVM. À savoir : Cranelift décrit moins bien les variables locales à un débogueur.
2. **Frontal à 8 fils** pour les crates de plus de 400 Ko de sources (`default_frontend_jobs`) ; `RUSTC_JOBS_FRONTEND` force un nombre. **Réglage jamais mesuré.**
3. **Métadonnées écrites avant la vérification des corps**, pour `cargo check` seulement. En `build` c'est impossible : elles contiennent la liste des instances
   génériques partagées, qui lit tous les corps ; une erreur de type faisait planter rustc.
4. **Cargo** : `check` en pipeline ; les crates aux plus grosses sources d'abord.

## Mesures
| Quoi | Avant → après | Confiance |
|---|---|---|
| `hub` à froid (`h2`, plus ancienne) | 135 → 94 s ; CPU 964 → 778 s ; RAM 1398 → 1353 Mo | faible : un passage chacun, machine chargée |
| `hub`, `check` après une modification (`h2`) | 5,14 → 5,08 milliards d'instructions | bonne : aucun gain, aucune perte |
| Référence seule (`tc/base`), `hub` | à froid 1130 milliards d'instructions ; après modification 23,2 | bonne |

Le premier jour, une « régression » de `cargo check` annoncée d'après le CPU n'existait pas : c'était la charge des autres. D'où la règle des instructions.

## À faire, dans l'ordre
1. **LTO : correctif écrit (`c4596cf`), en cours d'essai.** Une bibliothèque qui doit contenir du bitcode passe par LLVM (`needs_llvm`, avec la condition même de LLVM,
   `need_bitcode_in_object`), et non dans `is_eligible` : sans l'option de Cargo `-C embed-bitcode=no`, tout `rustc` lancé à la main aurait quitté Cranelift, donc `faux.sh` ne
   l'aurait plus essayé. `juste.sh` a deux essais LTO de plus et dit quel moteur a servi. Reste l'essai officiel `tests/run-make/reproducible-build-2`.
2. **Mesurer `h4`** contre `tc/base` : `alterne.sh v4 1 hub dev,dev-inc,check,check-inc base h4`. Instructions et RAM d'abord.
3. **Valider puis intégrer** `coupure`, puis `incremental`, chacune avec l'ordre donné dans sa note. Une à la fois, essais entre les deux.
4. **PGO et BOLT** (`final`) une fois les branches réunies : c'est le gain le plus sûr, partout, en CPU aussi.
5. **Suites officielles** sur l'ensemble : `tests/ui`, `tests/incremental`, `tests/run-make`, et celles de Cargo. `-Zearly-metadata-always` force le point 3 partout.
6. **Ajouter une ligne dans une grosse crate** coûte 2 fois plus qu'une constante, un appel 3 fois plus : cause inconnue, probablement le prochain gros gain.
7. Régler le nombre de fils ; essayer `-Zshare-generics=no` et des informations de débogage réduites pour les dépendances.
8. Seulement ensuite, proposer à l'utilisateur une installation. La chaîne doit contenir clippy, rustfmt, rustdoc et les std musl et i686 du paquet actuel.

## Construire et vérifier
Dans `~/.cache/rustc-rapide` (préparé par machine, voir `LOCAL.md`) : `suite.sh <journal> <nom> <fils>` construit, copie dans `tc/<nom>` et passe `juste.sh` et `faux.sh`.
Ne jamais refaire `tc/<nom>` pendant qu'il sert. Environ 10 minutes sur 7 à 9 fils, jusqu'à 700 Mo de RAM par fil : 12 fils ont épuisé la mémoire d'une machine de 16 Go.

## Écarté
- Nightly 1.103 : refuse `asn1-rs` 0.6.2. Serveur `rustc` persistant : un démarrage ne coûte que 9 ms. `hint-mostly-unused` : aucun gain avec Cranelift.
- Paralléliser la traduction AST → HIR : elle crée des définitions, dont l'ordre doit rester le même d'un build à l'autre.
- mimalloc : moins d'instructions, mais plus de RAM. Voir [pgo.md](pgo.md).
