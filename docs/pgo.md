# Reprise : la chaîne de construction optimisée (PGO, ThinLTO, BOLT)

Arrêté le 29/12/2026 à 15 h 36, en pleine construction instrumentée. **Aucune version optimisée n'existe encore, et rien n'est mesuré « avant/après ».**
Le script est écrit en entier, mais seule sa première étape (`instr`) a tourné, sans aller au bout.

## Prochaine étape exacte
Depuis `ows`, machine au calme (il envoie la branche et les scripts à `workstation`, puis s'y relance) :

    J=12 setsid nohup ~/.cache/rustc-rapide/final.sh rapide-v1 final > ~/.cache/rustc-rapide/logs/final.out 2>&1 < /dev/null &

1. Si `rapide` a avancé : d'abord `git -C ~/.cache/rustc-rapide/src/patch-final rebase rapide`. Mieux : fusionner les deux commits de `final` dans `rapide`.
   Sans eux, le script les applique par `git am`, ce qui crée un nouveau commit (donc une nouvelle empreinte) à chaque lancement.
2. Ce qui est déjà compilé est repris (`build-instr`). Reste dans `instr` : la dylib Cranelift, la std, la fin de cargo. Puis les étapes jamais essayées, ci-dessous.
3. Journaux sur `workstation` : `logs/final-<étape>.log` ; temps par étape : `final/temps-rapide-v1.txt`. Une étape ratée se relance seule avec la même commande.
4. Mesurer, sur `workstation` au calme : `python3 final/compare.py 3 base,nu,rapide-v1 hub:dev hub:dev-inc hub:check hub:check-inc` (puis fleet, apps, natif).

## Où sont les choses
| Quoi | Où |
|---|---|
| `final.sh` (la version à jour), `final/` (entraînement, bancs, correctif bootstrap), `alloc/` (allocateurs, pages énormes) | `ows`, `~/.cache/rustc-rapide/` |
| Branche `final` = `rapide` (18fb408) + 2 commits de bootstrap, tête 3dfad0d | `ows`, worktree `src/patch-final` |
| Sources, `build-instr/` (rustc instrumenté fini, Cranelift coupé), `build-cargo-instr/` (cargo coupé sur ses dernières crates) | `workstation`, `src/rustc-1.100.1-src` |
| `tc/base` ; `tc/nu` = copie de `h4` de `workstation2` (18fb408, non optimisé) : l'« avant » des mesures ; `tc/1.100.1` officiel | `workstation` |
| Image rdock `rustc-bolt` (llvm-bolt 23.1.8) | `workstation`, prête |
| Tableaux bruts des allocateurs | `ows`, `reprise/pgo-journaux/` |

Supprimables sur `workstation`, tout vient de moi : `tc/a-*`, `tc/off-b`, `alloc/je-*`, `target/micro`.

## Ce qui marche (vérifié)
- **Tout au stage 1** : bootstrap réserve PGO, LTO et BOLT au stage 2. La variable `RUSTFLAGS_COMPILATEUR` (1er commit de `final`) les donne à rustc, Cranelift et
  aux outils, jamais à la std. On évite une compilation entière de rustc. Le rustc instrumenté se construit ainsi.
- **Chemins de la std** (2e commit) : `/rustc/20ddd017…/library/`, l'empreinte officielle lue dans `git-commit-hash`. Écrit, compilé, mais pas encore vérifié dans une
  std produite. `rustc -vV` garde l'empreinte de notre commit. Sans ce commit, `remap-debuginfo` devrait changer les options de toutes les crates à chaque commit.
- **Les compteurs matériels** (`final/compte.c`, utilisés par `micro.py`) marchent sans droits : instructions et cycles restent lisibles sur une machine chargée.

## Écrit mais jamais exécuté
- `entraine`, `opt`, `cargo`, `bolt`, `std`, `assemble`, `juste`. Points à surveiller :
  - `-Clto=thin -Zdylib-lto` sur la dylib Cranelift, que la version officielle ne fait pas ;
  - la RAM pendant le ThinLTO de `rustc_driver` (15 Go, souvent partagés) : baisser `J` si besoin ;
  - `strip` ne touche que `bin/` : vérifier que BOLT a bien retiré les relocations des deux `.so` (taille) ;
  - `juste.sh` reçoit `RUSTDOC=` de la chaîne : sans lui, les essais de doc échouent avec le rustdoc du système.
- La chaîne vise clippy, rustfmt, rustdoc et les trois std (gnu, musl, i686). `workstation` a `musl-gcc` et compile en `-m32`. clippy et rustdoc ne sont pas instrumentés :
  environ dix minutes sur un seul fil.
- `cargo-native-static` et `static-libstdcpp` : le cargo de `h2` dépend de `libgit2.so.1.9` et `libssl.so.4`, donc n'est pas déplaçable.

## Chiffres obtenus
Tous sur le rustc **officiel** 1.100.1 (pas le nôtre), 12 crates de `hub` rejouées une à une, 2 passes, machine chargée (30 à 45 pour 12 fils).
**Fiables** : instructions, à 1 % près. **Assez fiables** : défauts de page, temps système. **À confirmer** : RAM (± 4 % d'un essai à l'autre). **À ne pas utiliser** : temps mur et CPU.

| Contre jemalloc par défaut | Instructions | Temps système | Défauts de page | RAM max | RAM moyenne |
|---|---|---|---|---|---|
| jemalloc `narenas:1` | -0,1 % | -31 % | -28 % | +2 % | +0,5 % |
| **jemalloc `narenas:2`** (retenu) | -0,1 % | -30 % | -24 % | -0,3 % | +0,5 % |
| jemalloc `narenas:4` | -0,1 % | -25 % | -18 % | -2 % | 0 % |
| jemalloc `thp:never` | 0 % | +16 % | +16 % | -12 % | -3 % |
| jemalloc `narenas:2,dirty_decay_ms:0` | +0,6 % | +31 % | +54 % | -5 % | -2 % |
| jemalloc `narenas:2` + `thp:always,metadata_thp:always` | -0,1 % | -4 % | -22 % | -3 % | +1 % |
| mimalloc 2 | -3,5 % | -18 % | +7 % | +8 % | +8 % |
| mimalloc 3 | -3,4 % | +109 % | -30 % | +14 % | +9 % |
| glibc | +3,4 % | -11 % | -7 % | 0 % | 0 % |

- `narenas:2` est figé dans `final.sh` (`JEMALLOC_SYS_WITH_MALLOC_CONF`). **À vérifier avant de le garder** : la contention sur une grosse crate à plusieurs fils ; ici les crates étaient seules.
- Démarrage d'un `rustc -vV`, sous charge : 36 ms de CPU pour `tc/base`, 17 ms pour l'officiel. Environ 80 % du temps de l'éditeur dynamique part en relocations (222 000).
- Temps des étapes : inconnus au calme. À 6 fils sous forte charge, le rustc instrumenté a pris environ 25 minutes.

## Écarté
- **mimalloc 2 et 3** : la RAM. Avec `MIMALLOC_ALLOW_THP=0`, mimalloc 2 garde -3,5 % d'instructions pour +4,5 % de RAM moyenne, mais +20 % de défauts de page.
- **`dirty_decay_ms:0`** : trop de temps système. **`-1`** : RAM max +4 %, sans gain net.
- **jemalloc compilé en v3** ou sans `cache-oblivious` : 0,1 % d'instructions ou moins.
- **Copier `build/` depuis `workstation2`** : le lien vers `workstation` passe par un relais à 0,8 Mo/s. Elle a téléchargé elle-même les archives officielles, sommes vérifiées.

## Pistes ouvertes
- **Pages énormes pour le code** (`alloc/thp.c`, préchargé avec `THP_CODE=25`) : 80 Mo de code chaud de `librustc_driver` et LLVM passent en pages de 2 Mo dans le cache du système.
  Gain **non mesuré** (essai coupé). Quand la mémoire est fragmentée, l'appel échoue et coûte 1 à 30 ms : à ne pas faire à chaque rustc sans précaution.
- **Relocations compactes** (`-Wl,-z,pack-relative-relocs`) : moins de lecture au démarrage. Pas essayé, vérifier que BOLT l'accepte.
