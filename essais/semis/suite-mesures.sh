#!/bin/bash
# suite-mesures.sh <chaîne> : toutes les mesures de hub, l'une après l'autre
cd ~/.cache/rustc-rapide-inc || exit 1; c=$1
python3 essai/semis/mesure.py $c hub build -v semis,froid,sccache,semis+sccache -n 1 > logs/mesure-hub-build.txt 2>&1
python3 essai/semis/mesure.py $c hub build -v semis -n 2 > logs/mesure-hub-build2.txt 2>&1
echo FIN >> logs/mesure-hub-build2.txt
