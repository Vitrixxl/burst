#!/bin/bash
# reunion.sh <chaîne> : la version réunie. Programme identique à celui d'un cache vide sur de vrais commits, sans LTO puis avec ; positions ; temps
cd ~/.cache/rustc-partage; c=$1; j() { n=$1; shift; echo "$(date +%T) $n"; "$@" > logs/r-$n.txt 2>&1; }; v() { ls target/$1-dumps/d | sort -t- -k1,1n | cut -d- -f2; }
pos() { (python3 outils/positions.py $c 51 10 1 & python3 outils/positions.py $c 52 10 2 & python3 outils/positions.py $c 53 10 0 & wait) | grep -v pareil; (FLAGS=-Cdwarf-version=5 python3 outils/positions.py $c 54 10 1 & FLAGS=-Copt-level=s python3 outils/positions.py $c 55 10 '"line-tables-only"' & wait) | grep -v pareil; }
S="python3 outils/suite.py $c"; export FROID=1 VERIF=1 COMMITS=1
j positions pos
j ripgrep env NOM=v $S ripgrep $(v ripgrep | tail -6)
j just-lto env NOM=l LTO=projet $S just $(v just | head -5)
j ripgrep-thin env NOM=lt LTO=thin $S ripgrep $(v ripgrep | tail -4)
j hub env NOM=v $S hub-git 80f8395 8220b32 d1e290a
j hub-lto env NOM=l LTO=fat $S hub-git 80f8395 8220b32
j just env NOM=v $S just $(v just | head -5)
