#!/bin/sh
# file.sh <sortie> <projets> <scénarios> <configs...> : les mesures, une à la fois
o=$1 p=$2 s=$3; shift 3; cd ~/.cache/rustc-rapide-inc; : > $o
for c in "$@"; do python3 bench.py $c -p $p -s $s >> $o 2>&1; done; cat $o
