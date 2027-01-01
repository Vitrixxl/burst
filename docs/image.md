# L'image du frontal (1er janvier 2027) : juste, mais éteinte

**Elle reste éteinte : sur la vraie suite des commandes de l'utilisateur, elle double les écritures sur le disque pour moins d'une minute gagnée sur 200 builds.** Le code est gardé dans la branche `image-corps` (`cd0c699b`), hors de la prochaine version.

## Ce que ça fait
Après avoir lu et résolu une crate, rustc se copie et écrit sa mémoire dans un fichier à côté du dossier incrémental. Au build suivant, si seuls des corps de fonctions ont changé (ou des lignes et commentaires juste après une fonction), il
rouvre cette copie et ne refait que ces corps. Tout le reste repart à froid. Aucun processus ne reste entre deux builds.

## Ce que ça coûte et rapporte
Grosse crate, un corps modifié, médiane de 4. Mo écrits après la compression de btrfs ; RAM propre aux processus, au pic.

| | écrit | RAM | instructions |
|---|---|---|---|
| `check`, sans image | 53 Mo | 793 Mo | 20,4 G |
| `check`, par l'image | 61 Mo | 301 Mo | 6,3 G |
| `check`, qui prend l'image | 224 Mo | 816 Mo | 21,9 G |
| `build`, sans image | 134 Mo | 892 Mo | 23,0 G |
| `build`, par l'image | 151 Mo | 564 Mo | 9,1 G |
| `build`, qui prend l'image | **308 Mo** | **1 147 Mo (+29 %)** | 29,0 G |

Le fichier fait 601 à 623 Mo, soit environ 170 Mo écrits une fois compressés. Sur un disque sans compression, il serait écrit en entier.

Rejoué sur la suite des commandes `cargo` de ses sessions passées, comme si chaque build était celui de la grosse crate, pour 200 builds (19 Go écrits sans image) :

| quand prendre l'image | écrit en plus | builds servis | temps gagné |
|---|---|---|---|
| comme aujourd'hui | environ 21 Go | 16 à 33 % | 8 à 47 s |
| au deuxième build de corps de suite, ou si la dernière a servi (simulé, pas écrit) | 6 à 8 Go | 7 à 18 % | 8 à 30 s |

Ce n'est pas une mesure mais une simulation : elle part du texte des modifications et de secondes prises au calme (1,14 s par build servi, 0,23 s par image prise). Les fourchettes viennent des fichiers changés par le shell, qu'on ne sait pas lire :
comptés comme de la structure, ou sautés.

## Pourquoi elle est éteinte
- **Elle sert trop peu.** La moitié des modifications touche la structure : une fonction ajoutée, un champ, un argument. 68 à 78 % des images remplacées n'avaient jamais servi.
- **Elle use le disque et monte la RAM**, alors qu'aucun des trois (temps, CPU, RAM) ne doit empirer.
- **Elle demande beaucoup de confiance.** Trois relectures neuves ont trouvé des défauts à chaque fois, dont un programme faux dans la première version. Tous ceux qu'elles ont trouvés sont corrigés ; sur `cd0c699b`, environ 12 860 builds par l'image
  ont été comparés au froid sans écart, et `tests/ui` passe comme avant. Une quatrième relecture était en cours quand le sujet s'est arrêté.

**burst 9 et la branche `uni8` contiennent encore une version plus ancienne**, qui accepte les changements de structure et n'a aucune des corrections des trois relectures, programme faux compris. Elle ne sert que si `RUSTC_IMAGE` est posée :
**ne jamais la poser**.

## Ce qui changerait la décision
1. **Des images bien plus petites, ou partagées par morceaux** : n'écrire que les pages changées depuis la précédente. À 20 Mo au lieu de 170, l'objection du disque tombe.
2. **Couvrir les changements de structure** : c'est là qu'est l'autre moitié des builds. Essayé, puis retiré : c'est de là que venaient presque tous les défauts.
3. **Ne la prendre que quand elle servira** : la règle du deuxième build divise les écritures par trois, mais perd environ la moitié des builds servis. Il faudrait mieux prévoir.

Il faut aussi que le `build` qui prend l'image ne monte plus en RAM : écrire la copie avant la génération de code, ou après.
