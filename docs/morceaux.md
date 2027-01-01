# Les secondes qui restent en `--release` après une modification, et la coupe des unités (1er janvier 2027)

**Après une modification, sans LTO : −23 à −31 % d'attente sur trois projets, −7 % sur `hub`**, à 6 fils, par-dessus ce que `release-suite` avait déjà gagné. Les programmes vont aussi vite. Branche `tranches`, partie d'`uni7` 8b0d8b07.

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
| Répartir entre plusieurs unités les 204 exemplaires de `tokio::task::task_local` de la grosse crate (369 000 à eux seuls) | pire partout : à froid +32 % d'instructions au lieu de +12 %, et 654 G au lieu de 522 G après le premier commit. Chaque unité recopie les petites fonctions que ces exemplaires utilisent |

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

Deux vrais programmes, 4 nombres d'unités chacun (`rgjust.sh`) :

| | En moyenne | Pire | |
|---|---|---|---|
| `rg`, 13 travaux | +0,03 % | +0,32 % | peu d'unités assez grosses pour être coupées (12) |
| `just`, 6 travaux | **+0,69 %** | +0,71 % | 53 unités coupées. Un million d'instructions de plus à chaque lancement, toujours le même : la libération d'un `BTreeSet` n'est plus intégrée dans le parseur |

Copier les voisines jusqu'à 100 instructions au lieu de 50 rattraperait sans doute `just`, pour 3 % d'instructions de compilation de plus sur une grosse crate. Pas retenu.

## Ce que `tests/ui` a trouvé
Avec `-O`, 4 unités, le débogage et **chaque unité coupée au plus fin** (`RUSTC_SIZE_OF_PARTS=1`). Quatre défauts que ni mes essais ni le banc ne montraient, tous corrigés :

| Défaut | Correction |
|---|---|
| **Programme faux** : deux noms de la même adresse (alias), séparés, étaient crus différents | une unité avec un alias n'est pas coupée |
| Une fonction `linkonce` disparaissait du seul morceau qui la définit | elle y reste si un autre morceau s'en sert |
| Un appel terminal obligatoire (`musttail`) séparé de sa cible : refusé sur PowerPC | les deux restent ensemble |
| Du code mort, pas encore effacé, devenait visible des autres morceaux et restait en vie avec tout ce qu'il utilise | il est effacé avant la coupe |

**Après correction**, suite entière : sans cache 21 991 passés et 140 échecs, les mêmes que l'agent de `release-suite` ; coupé au plus fin, ces 140 échecs plus `statics/const_generics.rs#opt`, qui attend que LLVM réunisse deux
constantes égales et dit lui-même que ce n'est pas garanti. 11 264 unités coupées, 47 980 morceaux.

Autres contrôles : `essais/morceaux/coupe.sh` (8 sur 8 : même sortie, mêmes paniques, même programme d'une construction à l'autre) ; `positions.py` coupé au plus fin : messages, piles d'appels et octets identiques avec ou sans cache.
La liste des lignes de débogage a parfois quelques entrées de plus ou de moins qu'avec les vraies lignes (4 sur 12 174), mais **aucune ligne n'est d'un seul côté** (`ecart.sh`) : la coupe recopie une fonction une fois de plus ou de moins.

**Une pile différente, sans défaut** (graine 58) : LLVM réunit les fonctions au code identique, et la pile nomme alors l'une pour l'autre. rustc officiel le fait aussi. Sur les 90 appels de cette crate, il en nomme mal 3 (6 avec une seule unité), notre
chaîne 3 avec ou sans la coupe normale, et 0 coupée au plus fin, parce que les deux fonctions sont dans des morceaux différents.

## Même programme qu'à froid, un vrai débogueur, des sections à soi
**À l'octet près, sur de vrais commits** (`outils/secondes/octets.py`) : après chaque commit, le build avec le cache rempli par les commits d'avant, puis toutes les crates du projet recompilées au même endroit, cache vide. Programmes et
`.rlib` comparés. L'essai échoue si rien n'est repris.

| | Commits | Fichiers différents | Unités et morceaux repris |
|---|---|---|---|
| `just` | 10 | **0** | 1 376 |
| `ripgrep` | 10 | **0** | 499 |
| Programme natif, `quick` | 12, dont 6 avec la version réunie | **0** | 2 749 |
| `hub` | 11 | **0** | 3 947 |
| Grosse crate | 3 | **0** | 1 792 |

**`gdb`** (`essais/morceaux/gdb/compare.py`) : le même programme, sans coupe puis coupé au plus fin, 5 jeux d'options (`-O`, 4 et 16 unités, `opt-level` 1 et `s`, pointeurs de pile gardés). Mêmes points d'arrêt, mêmes piles, 520 valeurs comparées, aucune
différente. Un ou deux arguments sont « optimized out » dans la version coupée et pas dans l'autre. Un défaut d'affichage trouvé, puis corrigé : une statique entièrement calculée à la compilation donnait « No symbol » au lieu de « optimized out ».
`llvm-dwarfdump --verify` : 0 erreur avec ou sans coupe quand l'éditeur de liens garde tout (`-Clink-dead-code`). Sinon il en signale des deux côtés, à cause des fonctions inutiles que l'éditeur de liens retire.

**Ce que des morceaux se partagent** (`partage.rs`, lancé par `programmes.sh`) : 12 modules avec `#[link_section]`, `#[used]`, des constructeurs dans `.init_array`, des statiques qui se citent en rond, des adresses comparées, des `thread_local!` avec
destructeur, des vtables et des paniques qui traversent les modules. Avec `coupe.rs`, 11 jeux d'options et 3 tailles de morceaux : 66 comparaisons, 0 différence, et deux constructions toujours identiques.

## Ce qui n'est pas fait
- Parfois, presque tous les morceaux d'une crate changent après l'import alors que peu d'unités ont changé (217 sur 224 pour 11 unités sur 94). **Cause** (`contenu.py`) : LLVM importe dans l'ordre des noms des unités. Une coupe bouge, 3 unités sur 62 changent de nom, et
  l'ordre change dans presque toutes les autres. Rangé maintenant par nom de fonction (`2c8dfdd6`) : 217 → 115 morceaux refaits dans ce cas, −18 % d'instructions. Ceux qui restent citent une unité qui a changé de nom.
  **C'est rare** : sur 20 vrais commits de `just` et `hub`, 913 → 903 morceaux refaits et −0,6 % d'instructions. Vérifié : `tests/ui` coupé au plus fin, 66 programmes, 13 commits à l'octet près.
- Une autre machine que x86-64, LTO (rien n'y change).

## Les secondes
`archlinux` seule, 6 fils, vrais commits, 1er janvier de 3 h 36 à 4 h 10. La référence est la même chaîne avec `RUSTC_SIZE_OF_PARTS=0`, qui se comporte comme `uni7`, mesurée juste avant. Un passage de chaque.

| | `just` (9 commits) | `hub` (11) | Programme natif, `quick` (8) | Grosse crate (3) |
|---|---|---|---|---|
| **Attente** | 58,4 → **45,0 s (−23 %)** | 134,3 → **124,8 s (−7 %)** | 160,1 → **110,1 s (−31 %)** | 191,6 → **135,6 s (−29 %)** |
| CPU | −18 % | −2 % | −34 % | −31 % |
| Instructions | −23 % | −5 % | −39 % | −34 % |
| RAM du plus gros rustc | pareille | +2 % | **+9 %** | −17 % |
| À froid, attente | 32,9 → 32,4 s | 109,1 → 110,4 s | 198,7 → 179,3 s | **153,6 → 165,6 s (+8 %)** |
| À froid, instructions | +2 % | +2 % | +1 % | **+12 %** |

**Rejoué sur d'autres nombres de cœurs** (`simule.py`, projection ; à 6 cœurs elle est 1 à 15 % sous la mesure) :

| Attente par build | `just` | `hub` | Programme natif, `quick` | Grosse crate |
|---|---|---|---|---|
| 12 cœurs | −35 % | −14 % | −12 % | −32 % |
| 20 cœurs | −37 % | −19 % | **−11 %** | −35 % |

- **`hub` gagne peu à 6 fils** : ses commits touchent plusieurs crates à la fois, il y a déjà du travail pour tout le monde.
- **Le programme natif gagne moins avec beaucoup de cœurs** : sans l'incrémental, son frontal passe de 1,2 à 3,7 s et devient le plus long. Le graphe de dépendances en `--release` (`release-graphe`) le lui rendrait.
- **La grosse crate paie à froid** : elle passe de 16 à environ 126 unités, qui recopient les mêmes petites fonctions. Son plus gros module fait à lui seul 369 000 : aucune règle qui garde un module entier ne peut le réduire.

## Combien d'unités pour la grosse crate
**Jusqu'à 128, comme livré.** En instructions, 32 semblait meilleur ; en secondes, non. `archlinux` réservée, 12 fils, 1er janvier à 7 h, même chaîne avec une taille d'unité réglable, à tour de rôle. Deux passages à froid, un passage des trois commits :

| Unités | À froid | CPU | Après trois vrais commits | CPU | RAM du plus gros rustc |
|---|---|---|---|---|---|
| 16 | 148,7 et 144,7 s | 1 102 s | 144,3 s | 915 s | 5,9 Go |
| 32 | 150,0 et 150,0 s | 1 151 s | 135,1 s | 846 s | 5,6 Go |
| **126** | 154,5 et 152,9 s | 1 196 s | **132,1 s** | **793 s** | **5,0 Go** |

Les 4 s perdues à froid sont rendues après quatre modifications. D'un passage à l'autre, le même build à froid varie de 4 s.

**Une crate de 1 million** (la plus grosse du programme natif, sous un profil qui ne fixe pas `codegen-units`), trois commits :

| Unités | À froid | Après trois vrais commits | CPU |
|---|---|---|---|
| 16 | 177,0 et 183,7 s | 34,9 s | 225 s |
| **32 (livré)** | 178,3 et 181,7 s | **34,1 s** | 206 s |
| 64 | 178,4 s | 39,3 s, dont un commit qui a tout refait | 260 s |

En instructions, mesurées plus tôt dans la nuit : à froid 3 192 G avec 16 unités, 3 348 avec 32, 3 438 avec 64, 3 492 avec 126, contre 3 104 sans la coupe.

## Fichiers touchés
`rustc_llvm` (`PassWrapper.cpp`) ; `rustc_codegen_llvm` (`back/lto.rs`, `back/write.rs`, `back/llvm_backend.rs`, `llvm/ffi.rs`) ; `rustc_codegen_ssa` (`back/write.rs`, `back/cache.rs`, `back/lto.rs`, `traits/write.rs`, `base.rs`) ;
`rustc_monomorphize` (`partitioning.rs`) ; Cargo (`deferred.rs`, `compiler/mod.rs`).
