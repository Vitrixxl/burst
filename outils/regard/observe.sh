#!/bin/bash
# observe.sh <chaîne> <projet> [build|check] : build complet qui note ce que chaque crate demande, puis la liste l-<projet>-<mode>. S'arrête si le build échoue : la liste serait fausse
R=$HOME/.cache/rustc-rapide/regard; cd $R; m=${3:-build}; n=$2-$m; rm -rf j-$n l-$n l-$n.sup j-$n-local cibles/$n-obs; mkdir -p j-$n j-$n-local cibles/$n-obs/debug
JOURNAL=$R/j-$n WRAP=$R/lazy.sh N=60 ./build.sh ../regard/tc/$1 $2 $m /dev/shm/regard-m > obs-$n.log 2>&1; tail -1 obs-$n.log; grep -aq "^error" obs-$n.log && { grep -a "^error" obs-$n.log | head -5; exit 1; }
cp -r /dev/shm/regard-m/debug/build cibles/$n-obs/debug/; nice -n 19 python3 listes.py j-$n cibles/$n-obs l-$n
