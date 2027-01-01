# Ne recompiler que ce qui a changé, et ne jamais deviner (branche `fraicheur`, pour burst 11)

Une seule règle partout : **on n'épargne une compilation que si tout ce qu'elle a vu est pareil.** Quand on ne peut pas le savoir, on fait comme le Cargo officiel.

## 1. Le contenu compte, pas la date
Un aller-retour de branche, une copie ou un enregistrement sans changement ne recompile plus rien. Un fichier remplacé par un plus vieux est vu.

Le défaut existe aussi dans le Cargo officiel : `cp -a`, `rsync -a`, `tar` ou `git archive` peuvent poser une source différente et plus ancienne, qui passe pour inchangée. Avec deux copies d'un projet et un même `CARGO_TARGET_DIR`, le build de la seconde rend le programme de la première, sans message.

Comme l'index de git, le fichier `dep-…` de chaque crate garde pour chaque source sa somme et ce que le disque en disait : date, `ctime`, taille, inode. Si tout est pareil, rien n'est lu. Sinon, la somme décide.

| Piège | Réponse |
|---|---|
| Fichier enregistré pendant la compilation | la somme est celle que `rustc` a lue. Sans elle, le fichier n'est cru que s'il n'a pas bougé depuis le départ ; au moindre doute, il est recompilé |
| Date remise comme avant, même taille, même inode | le `ctime` change, et personne ne peut le choisir |
| Deux écritures dans le même instant, disque sans nanosecondes | un état n'est noté que si le fichier a plus de deux secondes |
| Horloge qui recule pendant la compilation | mesurée avec l'horloge monotone ; tout ce qui a bougé depuis est douteux |
| `include_bytes!` d'une image | `rustc` donne la somme de rien : Cargo prend la sienne |
| Fichier du projet hors du paquet, `env!("CARGO_MANIFEST_DIR")` | notés par rapport au paquet : chaque copie regarde les siens |
| Script de construction, documentation | la règle des dates reste ; en plus, un fichier surveillé remplacé, ajouté ou effacé avec une vieille date relance le script |
| `cargo package`, `cargo publish` | les dates comptent encore : une vérification doit compiler |

Le format ne change pas pour les autres : l'état est écrit après la fin du fichier, que les autres Cargo ne lisent pas.

## 2. Ce que les macros lisent sans le dire
Une macro peut lire une migration, lister un dossier ou regarder une variable sans prévenir personne. On la relance alors avec `touch`, ou en modifiant autre chose. Notre `rustc` note ce que chaque macro a regardé. Une crate touchée, ou dont une dépendance a changé sans qu'elle le voie, n'est donc épargnée que si ses macros verraient la même chose.

| Ce qu'une macro fait | Ce qu'on sait |
|---|---|
| Lire un fichier, lister un dossier, regarder une variable | noté, et comparé |
| Lancer un programme, lire l'heure, le réseau, le hasard, le dossier courant, écrire un fichier | inconnu : la crate est recompilée chaque fois que l'officiel le ferait |
| Appeler le noyau sans la bibliothèque C (`rustix`) | inconnu aussi : Cargo le voit dans ses dépendances |

Même règle pour un script de construction lui-même, et pour une **bibliothèque native** qu'aucun script ne fabrique dans son dossier : `-L native=lib`, un objet ou un script d'éditeur de liens passé en argument, une bibliothèque statique du système. Personne ne sait quand elle change, donc une nouvelle date compte.

Même règle encore pour ce que `rustc` ne note pas :

| Quoi | Ce qu'on fait |
|---|---|
| Fichier lu par l'assembleur (`.incbin`, `.include`, dans le code ou dans un `.S` inclus) | toujours refait, et la session incrémentale d'un voisin n'est pas reprise |
| Éditeur de liens ou enveloppe de `rustc` rangés dans le dépôt, options dans un `@fichier` | toujours refait : un script peut en lire un autre |
| Les mêmes, hors du dépôt (`sccache`, `mold`) | leur contenu est comparé, et l'enveloppe doit être la même |
| `LIBRARY_PATH` posée | ce qui est lié est toujours refait |

**La `coupure` avait ce défaut depuis burst 9** : modifier un corps dans une crate et ajouter une migration donnait un programme sans la migration, là où l'officiel, qui recompile tout, la voit.

## 3. Un worktree neuf part de son voisin, sans deviner
- **Les scripts tournent toujours ici**, dans un `OUT_DIR` vide, comme avec l'officiel. Personne ne sait ce qu'ils lisent : le commit git, un `.env` ignoré, une variable.
- **Ce que le voisin a compilé derrière attend leur verdict.** Il n'est gardé que si le script dit exactement la même chose et écrit les mêmes fichiers, et si rien n'a bougé dans les sources pendant ce temps.
- **Une macro qui demande où est le projet** fait recompiler sa crate, à partir du cache incrémental du voisin : on ne peut pas savoir ce qu'elle en a fait (un nom, une somme).
- **Un fichier que le script a déclaré et qui diffère chez le voisin**, ou qu'il a touché depuis : rien de ce qui suit n'est gardé, même si le script redonne la même chose.
- **Une bibliothèque native d'ailleurs, ou une macro qu'on ne peut pas suivre** : rien n'est repris.
- **Build interrompu** : tant que le verdict n'est pas connu, c'est comme si rien n'avait été copié.

### Ce que ça coûte et ce que ça rapporte
Premier build d'un worktree neuf, en milliards d'instructions (deux passages, 1er janvier 2027, `rustc` de burst 9) :

| | Officiel | burst, semis coupé | burst, nouveau semis |
|---|---|---|---|
| Espace de travail de dix-huit unités locales, `build` | 1 129 | 91 à 147 | 0,9 |
| le même, `check` | 577 | 33 à 88 | 0,6 |
| Une seule grosse crate, `build` | 1 094 | 196 à 238 | 33 |
| la même, `check` | 628 | 116 à 159 | 22 à 64 |

- La grosse crate est recompilée parce que son code contient `env!("CARGO_MANIFEST_DIR")`. Le semis de burst 9 la recompile aussi, au même prix : la règle sur les macros et les scripts ne coûte rien sur ces deux projets. Aucun n'a de script à lui.
- Un projet dont les macros demandent où il est (`rust-embed`, `num_enum`, `sqlx`) recompile les crates qui s'en servent, à partir du cache incrémental du voisin. Pas encore mesuré.
- Rien de changé : au plus 0,2 % d'instructions en plus.

### Et le magasin ?
Il ne devine pas non plus : les variables visibles et les dossiers du système font partie de la clé, et un contexte nouveau relance les scripts. Sur 84 scripts de crates de registre de vrais projets, la plupart ne regardent que leur paquet et `rustc`. Ceux qui compilent du C lisent les en-têtes du système : un en-tête modifié à la main dans un sous-dossier de `/usr/include` n'est pas vu. Deux appellent `git`, sans effet sauf si le dossier personnel est lui-même un dépôt.

## 4. Les dates que lit encore notre code, et pourquoi c'est juste
| Où | Ce que la date décide | Pourquoi |
|---|---|---|
| Crates locales, `newest` | si une sortie de `target` est plus récente qu'une autre | `rustc` et Cargo écrivent ces fichiers l'un après l'autre ; c'est la règle officielle |
| `relier` | si la bibliothèque standard a changé | égalité de chemin, taille et date |
| `raccord` | si un programme ou un objet est celui qu'on connaît | égalité de disque, inode, taille et date |
| Cache des unités en `--release` | quel compilateur a fait l'entrée | égalité ; les entrées sont nommées par leur contenu |
| `.rustc_info.json` | si `rustc` a changé | égalité ; chaque burst a aussi son numéro de commit |
| Magasin : dossier surveillé hors du paquet | si quelque chose y a bougé | noms, dates, `ctime`, tailles, inodes de tout le dossier (avant : seulement la date la plus récente) |
| Magasin : système et `PATH` | si quelque chose a été installé | date et `ctime` des dossiers ; les scripts sont relancés au moindre changement |
| Magasin : fichier nommé dans une option de `rustc` | quelle entrée prendre | c'est maintenant son contenu, jusqu'à 8 Mo |
| `rustc`, fichiers lus par les macros | si la somme qu'il donne est sûre | il ne regarde que la date : Cargo vérifie le `ctime` derrière lui |
| Ménage du magasin et des caches, ordre des voisins | ce qui est vieux, ou essayé en premier | se tromper coûte du temps, jamais un programme faux |

## Ce qui change pour qui s'en sert
- **`touch` ne force plus une recompilation sans raison.** `cargo clean -p <crate>` le fait, ou `CARGO_CONTENT=0`, avec lequel une date neuve compte toujours.
- **Un essai qui force par `touch` ne force plus rien**, et peut passer sans rien prouver. `relier` l'a fait. `coupure`, `relier` et `fils/plante.sh` posent maintenant `CARGO_CONTENT=0`.

## Limites connues
- En développement, `rustc` lui-même ressort l'ancien fichier d'un `.incbin` de son cache incrémental, même recompilé. L'officiel aussi.
- Un programme qui écrit dans une source par `mmap` peut la modifier sans changer son `ctime` tout de suite. git a la même.
- Une bibliothèque native réécrite sur place avec la même taille et la même date n'est pas vue par `raccord`.
- Une bibliothèque demandée par `#[link]` dans le code, sans script ni `-L`, et trouvée dans un dossier du système, n'est pas suivie.
- Une crate qui a des macros, compilée avec `CARGO_SEMIS=0` par un `rustc` qui n'écrit pas ce qu'elles lisent, est recompilée à chaque nouvelle date, comme avec l'officiel.
