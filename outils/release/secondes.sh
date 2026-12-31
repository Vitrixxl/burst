#!/bin/bash
# secondes.sh <chaîne> : les 12 commits de hub avec puis sans le cache, une ligne puis une constante en alternant (3 fois), la vitesse de melange (13 et 19 unités), la RAM
cd ~/.cache/rustc-partage; c=$1; H="80f8395 0d441e8 78a6486 8220b32 ac81ef2 d1e290a e860cdb db2e7fc dfe7bdc 79e701f edec678 34dff46"
echo "== hub avec"; NOM=g FROID=1 COMMITS=1 python3 outils/suite.py $c hub-git $H; echo "== hub sans"; SANS=1 NOM=n FROID=1 COMMITS=1 python3 outils/suite.py $c hub-git $H
for p in just ripgrep; do :; done
bash outils/melange.sh $c - mel/c 13 19; python3 outils/vitesse-melange.py target/mel a c
for e in E C; do echo "== ram avec"; python3 outils/parcrate.py $c hub-git-$c-g $e; echo "== ram sans"; CARGO_MODULE_CACHE=0 python3 outils/parcrate.py $c hub-git-$c-n $e; done
for k in 1 2 3; do echo "== alterne avec $k"; NOM=al python3 outils/suite.py $c hub E C; echo "== alterne sans $k"; SANS=1 NOM=an python3 outils/suite.py $c hub E C; done
