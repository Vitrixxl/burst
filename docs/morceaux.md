# Les secondes qui restent en `--release` après une modification, et la coupe des unités (1er janvier 2027)

@@RESUME@@

## Où partent les secondes
Plus long chemin d'un build, remonté depuis la fin, commit par commit (`outils/secondes/chemin.py`). Vrais commits, version `release-suite`, 6 fils, machine calme. Secondes en moyenne par build :

| | `just` | `ripgrep` | `hub` | Gros programme natif, `quick` | Grosse crate |
|---|---|---|---|---|---|
| **Attente** | **6,2** | **2,4** | **12,4** | **22,4** | **74,4** |
| LLVM, 1ᵉʳ passage | 1,3 | 0,5 | 2,2 | 6,9 | 20,4 |
| LLVM, 2ᵉ passage | 2,9 | 0,9 | 3,4 | 10,5 | 30,6 |
| Frontal | 1,3 | 0,4 | 3,0 | 2,2 | 18,3 |
| Génération de l'IR | 0,3 | 0,2 | 1,5 | 1,4 | 1,6 |
| Clé du cache | 0,2 | 0,1 | 0,5 | – | 2,4 |
| Édition de liens | 0,1 | 0,1 | 0,2 | 0,1 | 0,3 |
| Cargo, attentes entre étapes | 0,1 | 0,3 | 1,7 | 1,4 | 1,0 |

- **Une seule unité fait attendre.** Tout le reste est fini quand elle passe encore deux fois dans LLVM, sur un seul fil.
- **Le correcteur de liens n'y gagnerait rien** : 2 % au plus.
- **Dans l'historique d'usage**, un programme natif compilé en `quick` (`-O` et `incremental = true`) fait 30 % du temps en `--release` sans LTO. Le cache des unités ne servait pas à ces profils.

## La coupe
Une fois que ThinLTO a importé dans une unité ce qu'elle utilise des autres, et avant le second passage, une unité d'au moins 16 000 instructions est coupée en morceaux d'environ 4 000, 16 au plus. Chacun est optimisé,
compilé et gardé dans le cache à part (`ModuleCutter`, dans `PassWrapper.cpp`).

- **Ce qui est appelé une seule fois est déjà intégré**, par le premier passage. Il ne reste à intégrer que de petites fonctions : chaque morceau reçoit une copie de celles de ses voisins qui ont au plus 50 instructions.
- **Les coupes ne dépendent que du contenu** : les fonctions sont rangées en suivant les appels, et on coupe à celle dont l'empreinte est la plus petite, près du milieu. Même source, même programme.
- **Une fonction importée n'est plus resimplifiée** dans chaque module qui l'importe, sauf si elle a changé depuis. Ça sert même sans la coupe.

### Essayé et changé
| Essai | Résultat |
|---|---|
| Couper avant ThinLTO : chaque morceau importe lui-même | +17 % d'instructions à froid sur la crate principale de `hub`, +5 % de temps sur tout `hub`. Chaque morceau rouvrait 21 modules |
| Importer puis couper, copies jusqu'à 100 instructions | même surcoût : les morceaux traitaient 1,8 fois les instructions de l'unité, à cause des copies |
| Aucune copie de voisines | +9 %, mais des programmes jusqu'à 1,8 % plus lents |
| **Copies jusqu'à 50 instructions** | retenu |
| Ranger par appels plutôt que dans l'ordre du source | presque rien sur les copies ; gardé, ça ne coûte rien |
| Couper toutes les unités | `hub` à froid +6 % : la moitié n'étaient coupées qu'en deux. D'où le seuil de 16 000 |
| 64 unités au lieu de 16 | programmes 2,9 % plus lents, mesuré par l'agent de `release-suite` |

## Les profils `-O` avec `incremental = true`
rustc sait reprendre une unité après ThinLTO, mais la clé (`ThinLTOKeysMap`) contient l'empreinte de chaque module importé : une unité change, toutes celles qui importent d'elle sont refaites, soit les 16. Cargo ne demande plus
l'incrémental quand le cache des unités peut servir et que le profil fixe `codegen-units`. `cargo check` le garde, et `CARGO_INCREMENTAL=1` le remet.

## La vitesse des programmes
23 travaux, un par crate connue (`outils/release/melange`), à 13 et 19 unités, en instructions exécutées. Référence : la même chaîne sans la coupe. 63 unités coupées en 534 morceaux.

| Réglage | En moyenne | Pire travail |
|---|---|---|
| **Retenu : à partir de 16 000 instructions, morceaux de 4 000** | **−0,16 %** | +0,48 % |
| Plus fin : à partir de 4 000 | −0,15 % | +0,69 % |

Un seul travail, `courbes`, gagne 4,5 % et tire ces moyennes vers le bas : il doit ça au saut des fonctions importées, pas à la coupe. Sans lui, la moyenne est de +0,04 %.

@@RG@@

## Ce que `tests/ui` a trouvé
Avec `-O`, 4 unités, le débogage et **chaque unité coupée au plus fin** (`RUSTC_SIZE_OF_PARTS=1`). Quatre défauts que ni mes essais ni le banc ne montraient, tous corrigés :

| Défaut | Correction |
|---|---|
| **Programme faux** : deux noms de la même adresse (alias), séparés, étaient crus différents | une unité avec un alias n'est pas coupée |
| Une fonction `linkonce` disparaissait du seul morceau qui la définit | elle y reste si un autre morceau s'en sert |
| Un appel terminal obligatoire (`musttail`) séparé de sa cible : refusé sur PowerPC | les deux restent ensemble |
| Du code mort, pas encore effacé, devenait visible des autres morceaux et restait en vie avec tout ce qu'il utilise | il est effacé avant la coupe |

@@UI@@

@@SECONDES@@

## Fichiers touchés
`rustc_llvm` (`PassWrapper.cpp`) ; `rustc_codegen_llvm` (`back/lto.rs`, `back/write.rs`, `back/llvm_backend.rs`, `llvm/ffi.rs`) ; `rustc_codegen_ssa` (`back/write.rs`, `back/cache.rs`, `back/lto.rs`, `traits/write.rs`, `base.rs`) ;
`rustc_monomorphize` (`partitioning.rs`) ; Cargo (`deferred.rs`, `compiler/mod.rs`).
