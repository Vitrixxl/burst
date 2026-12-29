#!/bin/bash
# perfinc.sh <chaîne> <sortie> [modif] [mode] : où passe le temps de rustc, fonction par fonction, après une modification (cible déjà amorcée par minc.py)
R=~/.cache/rustc-rapide-inc; cd $R; export LD_LIBRARY_PATH=$R/dl/perf/usr/lib
MESURE_PERF=$2 ./minc.py $1 ${4:-build} -n 1 -j ${J:-1} ${3:-const} > /dev/null 2>&1
dl/perf/usr/bin/perf report -i $2 --stdio --no-children -s ${S:-symbol} --percent-limit ${PCT:-0.35} 2>/dev/null | grep -E '^ +[0-9]' | sed -E 's/<[^<>]*>//g; s/  +/ /g' | cut -c1-${L:-170} | head -${N:-90}
