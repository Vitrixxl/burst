#!/bin/bash
# alterne.sh <étiquette> <tours> <projets> <scénarios> <configs...> : les configs tour à tour, puis le tableau
cd ~/.cache/rustc-rapide; e=$1 n=$2 p=$3 s=$4; shift 4; mkdir -p series; export RESULTATS=$PWD/series/$e.jsonl; : > $RESULTATS
for t in $(seq $n); do for q in ${p//,/ }; do for c in "$@"; do python3 bench.py $c -p $q -s $s; done; done; done > series/$e.log 2>&1
python3 tableau.py $e "$@"
