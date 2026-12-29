#!/bin/bash
# suis.sh <journal> <nom à figer ou -> <cibles…> : construit, montre les erreurs, puis fige et passe juste.sh si tout va bien
j=$1 n=$2; shift 2; cd ~/.cache/rustc-rapide; ./calme.sh 30 2500 ./x.sh $j build --stage 1 "$@" -j 8 > logs/$j.suivi 2>&1
head -2 logs/$j.suivi; grep -aE "^(error|warning: unused|warning: unre)" -A12 logs/$j.log | awk '!v[$0]++' | head -150; tail -n 1 logs/$j.log | cut -c1-200
grep -q '^code 0' logs/$j.suivi || exit 1
[ $n = - ] || { bash ./fige.sh $n && bash ./juste.sh $n $n; }
