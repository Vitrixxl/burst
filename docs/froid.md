# Le premier build d'un projet entier : où partent les secondes (1er janvier 2027)

**Une grosse crate attend presque seule, sur 1 à 4 cœurs : c'est là qu'il reste beaucoup à gagner. Un projet de 400 petites crates remplit déjà la machine : il lui faut moins de CPU.**

## Le tableau
`uni-v8`, `ows`, 20 fils, réservée, sans le magasin, dossier neuf. Deux passages sans profil (`outils/froid/neuf.py`) :

| | `hub`, `check` | `hub`, `build` | Grosse crate et dépendances, `check` | `build` |
|---|---|---|---|---|
| **Attente** | 5,9 et 6,2 s | 8,7 et 8,5 s | 15,2 et 15,0 s | 18,7 et 18,6 s |
| Objectif ÷ 4 | 3,8 s | 6,7 s | 9,1 s | 16,6 s |
| CPU | 91 à 94 s | 136 s | 98 s | 129 s |
| dont noyau | 16 s | 23 s | 14 s | 18 s |
| Cœurs occupés (avec profil) | 16 | 16 | **7** | 7 |

**La grosse crate en `check`** part à 5,0 s, quand le C de SQLite est compilé (4,0 s sur un cœur), puis met 10,0 s :

| | Durée | |
|---|---|---|
| Lire, dérouler les macros, résoudre les noms, abaisser | 1,7 s | un seul fil, dont 0,6 s de macros procédurales |
| « Cohérence » | 5,0 s | en fait la vérification de 10 800 corps, par le fil principal et 4 places d'aides. Aucune fonction géante : la plus longue prend 0,1 s |
| Écrire l'interface | 2,1 s | un seul fil |
| Le reste | 1,2 s | un seul fil |

**Le `check` de `hub`**, temps des fils principaux avant que les crates suivantes puissent partir (50 s en tout) : vérifier des corps 10 s, lire et dérouler 6 s, règles sur les éléments et les `impl` 6 s, construire le MIR 2 s. Les macros et les scripts de construction prennent 23 des 81 s de CPU des rustc.

## Ce qui a été mesuré pour chaque piste
| Piste | Résultat |
|---|---|
| **Plus de fils dans une grosse crate en `check`** (4 aujourd'hui), crate seule, 2 passages | 4 : 9,5 s ; 6 : 8,6 ; 8 : 8,1 ; 10 : 7,9 ; **12 : 7,7** ; 16 : 7,6. CPU 23,6 s à 4, 26,6 à 8, 30,1 à 12. RAM +3 % à 12 |
| **L'interface d'abord, le reste après** | `required_panic_strategy`, un champ utile à l'édition de liens seulement, fait construire le MIR de tous les corps avant d'écrire l'interface : 7,7 s dans `hub`. Avec les fermetures (4,3 s) et les règles (6,0 s), la chaîne d'attente passe de 6,2 à 5,1 s, mais les cœurs sont déjà pleins : rejoué sur 20 fils, −1 à −9 % |
| Écrire l'interface à plusieurs fils en `check` | pas essayé. En `build`, des aides s'en occupent et l'écriture prend encore 2,6 s |
| Un rustc déjà démarré, dupliqué pour chaque crate | écarté : 9 ms pour une crate vide (25 avec l'officiel), soit 3 % du CPU au plus |
| Demander la mémoire par paquets de 64 Ko | écarté : 223 → 158 ms de noyau par Go, pour 21 Go demandés par `hub`, soit 2 % du CPU |

## Écrit : plus de fils pour le premier `check` d'une grosse crate (branche `froid2`)
| Commit | |
|---|---|
| Interface d'avance | les fils d'appoint préparent l'écriture des métadonnées en `check`, comme ils le faisaient déjà en `build` |
| Forme des coroutines | ils calculent aussi la forme des fonctions `async`. Le fil principal en transformait plus d'un millier, seul, pendant 2 s |
| Douze fils | au premier `check`, la moitié de la machine au plus |
| Seulement si ça sert | un fil de plus par millier de fonctions, à partir de quatre. Sans ça, la pointe de RAM de `hub` montait de 5 % sans rien gagner. **Il en reste sans doute 3 %** : 958 → 989 Mo sur dix paires, machine chargée (± 2 %), hausse dans huit |

Grosse crate seule, `ows`, chaînes sans profil, trois passages à tour de rôle : **12,5 → 8,3 s** ; avec ses dépendances, 19,0 → 15,3 s (machine un peu bruitée). Instructions de tout le build +0,7 %, pointe de RAM 2 165 → 2 060 Mo (−5 %).

**Les jetons de Cargo bornent le tout** : trois grosses crates à la fois avec 8 places consomment 8,0 cœurs au plus, d'après le noyau. Compter les fils « actifs » dans `/proc` trompe : ils se relaient pendant qu'on les compte.

**Vérifié** : `fils` (4 561 fichiers, 1 fil contre 12, 0 différent), `corpus.py --fils 12` en `check`, `check-inc` et `build`, `tests/ui` avec 12 fils, `jetons.py`. Sans `--fils`, `corpus.py` en `check` n'utilise qu'un fil et n'essaie rien de tout ça.

**Défaut ancien trouvé en route, pas corrigé** : en `build`, dès deux fils, une crate qui dépasse une limite de récursion très basse perd le message « queries overflow the depth limit! ». La compilation échoue quand même.

## Les outils (`outils/froid`)
- `neuf.py` : un build neuf, chaque rustc profilé, cœurs occupés toutes les 50 ms, vrai graphe de Cargo.
- `lit.py` : la charge, le plus long chemin étape par étape, et le rejeu sur N cœurs (`SIM` : chaque étape deux fois plus courte).
- `propre.py` : temps propre de chaque requête, avant et après l'interface. `pistes.py` : rejoue en déplaçant du travail.
- `fils.sh` : la grosse crate seule selon le nombre de fils.

Réserve : le rejeu ne connaît pas le travail des aides ; il est calé sur la mesure en lui donnant moins de cœurs.
