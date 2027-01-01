#!/bin/bash
# serie.sh <chaîne> : à froid, check et build, deux projets : deux passages sans profil (les secondes), un avec (où elles partent). Attend que la machine soit libre, puis la réserve
d=~/.cache/rustc-rapide; moi=$(basename $(dirname $(readlink -f $0)) 2>/dev/null); autres() { for t in $d/taches/*/; do n=$(basename $t); case $n in neuf-*) continue;; esac; [ -f $t/sid ] && [ ! -f $t/code ] && kill -0 $(cat $t/sid) 2>/dev/null && return 0; done; return 1; }
k=0; while [ $k -lt 3 ]; do if autres || [ -n "$(find $d/RESERVEE -mmin -60 2>/dev/null)" ]; then k=0; else k=$((k+1)); fi; sleep 2; done
echo "agent tranches : builds à froid, 12 min à partir de $(date +%H:%M)" > $d/RESERVEE; date; cd $d/neuf
for p in hub fleet; do for s in check build; do for i in 1 2; do PROFIL=0 python3 neuf.py $1 $p $s $1-$p-$s-s$i; done; python3 neuf.py $1 $p $s $1-$p-$s; done; done
grep -q "agent tranches" $d/RESERVEE && rm $d/RESERVEE; date
for p in hub fleet; do for s in check build; do python3 lit.py $1-$p-$s SIM; done; done
