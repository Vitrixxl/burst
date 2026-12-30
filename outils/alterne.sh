#!/bin/bash
# alterne.sh <étiquette> <tours> <projets> <scénarios> <configs...> : les configs tour à tour, puis le tableau (VITE=1 : sans attendre le calme, seules les instructions comptent)
cd ~/.cache/rustc-rapide; e=$1 n=$2 p=$3 s=$4; shift 4; mkdir -p series; export RESULTATS=$PWD/series/$e.jsonl; : > $RESULTATS
for t in $(seq $n); do for q in ${p//,/ }; do for c in "$@"; do python3 bench.py $c -p $q -s $s ${VITE:+--vite}; done; done; done > series/$e.log 2>&1
python3 tableau.py $e "$@"
