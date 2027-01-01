#!/bin/bash
# fils.sh <chaîne> <passages> <nombres de fils…> : la grosse crate seule, check à froid, selon le nombre de fils du frontal. Attend et réserve la machine
d=~/.cache/rustc-rapide; autres() { for t in $d/taches/*/; do n=$(basename $t); case $n in neuf-*) continue;; esac; [ -f $t/sid ] && [ ! -f $t/code ] && kill -0 $(cat $t/sid) 2>/dev/null && return 0; done; return 1; }
k=0; while [ $k -lt 3 ]; do if autres || [ -n "$(find $d/RESERVEE -mmin -60 2>/dev/null)" ]; then k=0; else k=$((k+1)); fi; sleep 2; done
echo "agent tranches : grosse crate en check selon les fils, 12 min à partir de $(date +%H:%M)" > $d/RESERVEE; date; cd $d; c=$1 p=$2; shift 2
for i in $(seq $p); do for j; do echo "j$j $(nice -n -0 python3 minc2.py $c ${MODE:-check} -c $c -j $j -t neuf froid 2>&1 | grep -v amorce | cut -c1-180)"; done; done
cd neuf; PROF_EVENTS=generic-activity,query-provider,query-blocked,function-args PROF_NOM=$(cat ~/.cache/rustc-rapide/neuf/grosse-crate) python3 neuf.py $c fleet check $c-fleet-requetes
grep -q "agent tranches" $d/RESERVEE && rm $d/RESERVEE; date
