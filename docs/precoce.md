# Raccourcir la chaîne des crates qui s'attendent (31 décembre 2026)

À froid, des cœurs restent libres parce que les crates s'attendent. Quatre pistes ont été chiffrées, puis essayées.

**Gardé** (branche `precoce`, une centaine de lignes dans Cargo) : un meilleur ordre de lancement. **Écarté** (branche `precoce-interface`, 1 900 lignes) : commencer une crate avant la
fin de celles dont elle dépend. Ça marche et donne les mêmes octets, mais c'est surtout un échange entre temps et RAM.

## Gardé : l'ordre de lancement
- **Un script qui compile du C compte pour ce qu'il coûte.** Tous les scripts avaient le même coût, minuscule. Celui de SQLite prend 6 s sur un seul cœur, et partait à
  la sixième seconde : c'est lui qui faisait attendre la plus grosse crate. Si le script dépend de `cc` ou de `cmake`, on compte ses sources C, quatre fois moins que du Rust.
- **Plusieurs fils pour les quelques chaînes les plus longues.** Une crate dont le `.rmeta` est sorti comptait encore pour toute sa longueur, et la suivante de la chaîne ne passait
  pas pour critique : elle compilait sur un seul fil. À l'inverse, devant une très grosse crate finale, presque toutes étaient critiques. Il n'y en a plus qu'une pour cinq places.
- Mesuré sur la grosse crate et ses dépendances, même rustc, 3 passages alternés de chaque : **36,9 → 35,1 s sur 12 fils** (12 de ceux d'`ows`), 32,5 → 31,8 s sur 20, sans un Mo ni une instruction de plus.
  Sur `hub`, qui compile peu de C : rien de mesurable.
- Vérifié : `coupure` 87 cas, `relier` 122, `magasin` 46, `semis` 61, `juste` et `faux`, sans échec. Suite de Cargo : 4 087 passés (22 d'entre eux demandent notre rustc) et 3 échecs, dont 2 connus et un qui demande une
  seconde cible installée. Mêmes octets que l'ancien Cargo sur les deux projets, au bruit habituel près.
- Un historique des vraies durées n'apporterait rien de plus : au simulateur, l'ordre estimé donne le même temps que l'ordre parfait.

## Écarté : l'interface précoce
Pour dérouler ses macros et résoudre ses noms, une crate n'a besoin que des modules, noms et macros des autres. rustc les écrivait donc à part, juste après la résolution, et Cargo
lançait les suivantes sur cette base ; elles attendaient ensuite le vrai `.rmeta` avant de vérifier quoi que ce soit. Les crates reliées n'attendaient le code des autres qu'au
moment de relier.

Mesures sur 20 fils, même rustc (pas optimisé par profil), médiane de 3 passages alternés ou plus, 1,5 à 2,5 cœurs pris par autre chose. D'un passage à l'autre, `hub` varie de 1 s :

| | `hub` | RAM | Grosse crate et ses dépendances | RAM |
|---|---|---|---|---|
| Cargo de `uni-v6` | 17,3 s | 1 476 Mo | 32,5 s | 3 359 Mo |
| **nouvel ordre** | 17,4 s | 1 465 Mo | 31,8 s | 3 358 Mo |
| + interface précoce | 16,6 s | **1 575 Mo** | 30,2 s | 3 401 Mo |
| Cargo de `uni-v6`, `-j16` | 17,1 s | 1 407 Mo | 33,9 s | 3 355 Mo |
| + interface précoce, `-j16` | 16,6 à 17,0 s | 1 428 à 1 469 Mo | 31,2 s | 3 360 Mo |

- À RAM égale, `hub` gagne 0 à 3 % : c'est le bruit. L'autre projet garde 2 % de plus que l'ordre seul à RAM égale, 5 % avec 43 Mo de plus : sa pointe vient de la dernière crate.
- Les crates en attente ne prennent presque rien (55 Mo à la pointe). La RAM monte parce que le même travail tient en moins de temps : les grosses crates tombent ensemble. C'est
  donc dans la nature du gain.
- Mille neuf cents lignes, et trois bugs trouvés en une journée, dont deux qui n'apparaissaient qu'une fois sur dix (une crate lue complète qui en cite une autre lue incomplète ; un
  `.rlib` de la distribution qui ne contient qu'un résumé). Avec elle, `relier` recompile aussi parfois un programme qu'il aurait suffi de relier.
- Le gain serait sans doute plus grand avec une chaîne optimisée, qui manque moins de cœurs. Pas mesuré ; au simulateur, la RAM monte dans la même proportion.

### Ce qu'elle a passé
- `essais/precoce/precoce.py` : 490 cas, 0 échec. Une chaîne de quatre à six crates, chacune correcte ou fausse à une étape de la compilation, comparée à Cargo sans interface : mêmes messages,
  même ordre, mêmes octets. Il y a eu 862 départs en avance, dans 362 cas, et 475 abandons, dans 224. Les 128 autres cas n'en ont pas, et c'est attendu : la première crate est fausse avant la
  résolution des noms, ou `-j1`.
- `essais/precoce/chaos.py` : des rustc gelés au hasard pendant un build à froid. `hub` 3 tours, l'autre projet 3 tours, 66 départs en avance et 3 000 gels à chaque tour sur ce
  dernier (pas comptés sur `hub`) : ni erreur, ni blocage, ni octet différent hors du bruit décrit ci-dessous.
- `outils/precoce/compare.py` : deux projets entiers, en `build` et en `check`. Mêmes messages, à une ligne d'état près (« Checking » ou « Compiling » pour une
  crate qui sert des deux côtés, selon celle qui part la première). Mêmes octets, sauf les bibliothèques incrémentales de l'espace de travail et une
  crate de crates.io : ce sont exactement celles qui changent déjà entre deux builds sans interface.

## Les pistes, au simulateur
`outils/precoce/simule*.py`, nourri par les vraies durées de `uni-v6` ; il retrouve la mesure à 6 % près. Sur 20 fils :

| | `hub` | Grosse crate et ses dépendances |
|---|---|---|
| aujourd'hui | 14,9 s | 31,4 s |
| coût du C compté | 14,9 s | 30,7 s (sur 12 fils : 39,3 → 36,0) |
| les crates reliées n'attendent les objets qu'à la fin | 14,6 s | 30,3 s |
| métadonnées avec les corps utiles, comme `check` | 13,0 s | 30,1 s |
| interface sans aucun corps, cœurs limités | 12,2 s | 29,9 s |

- Plus de fils pour la grosse crate seule : 8 au lieu de 6 donnent −7 % de temps et +6 % de CPU ; 10 ne donnent rien de plus. Laissé à 6.

## Si on y revient
- **Un ordonnanceur qui connaît la RAM de chaque crate** : au simulateur, la pointe de `hub` baisse de 15 % sans perdre de temps, même sans interface précoce. Mais il faut
  la vraie RAM, notée au build précédent ; l'estimer d'après la taille des sources ne marche pas. C'est aussi ce qui pourrait rendre l'interface précoce acceptable (−10 % de temps à +4 % de RAM).
- `check` montre les messages des crates suivantes après une erreur, alors que Cargo officiel ne les aurait pas lancées : à trancher, indépendamment de tout ceci.
