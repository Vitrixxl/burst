#!/bin/bash
# tout.sh <chaîne> : les bancs les uns après les autres, 5 fils ; bilans dans liens/tout-<chaîne>.txt
cd ~/.cache/rustc-rapide; c=$1; J=liens/tout-$c.txt; : > $J; export TMPDIR=/tmp; N="nice -n 19 ionice -c3 taskset -c 0-4"; mkdir -p /dev/shm/liens/petits /dev/shm/liens/semis
dit() { echo "== $(date +%T) $*" >> $J; }
dit raccord; $N python3 essai/raccord/raccord.py $c -j 4 --ou /dev/shm/liens/petits > liens/t-raccord-$c.txt 2>&1; tail -1 liens/t-raccord-$c.txt >> $J
dit raccord avec le semis; $N python3 essai/raccord/raccord.py $c -j 4 --semis --ou /dev/shm/liens/petits > liens/t-raccord-semis-$c.txt 2>&1; tail -1 liens/t-raccord-semis-$c.txt >> $J
dit relier; $N python3 essai/relier/relier.py $c -j 4 > liens/t-relier-$c.txt 2>&1; tail -2 liens/t-relier-$c.txt >> $J
dit coupure; $N python3 essai/coupure/coupure.py $c -j 4 > liens/t-coupure-$c.txt 2>&1; tail -2 liens/t-coupure-$c.txt >> $J
dit semis; $N python3 essai/semis/semis.py $c -j 4 --fils 2 --ou /dev/shm/liens/semis > liens/t-semis-$c.txt 2>&1; tail -2 liens/t-semis-$c.txt >> $J
dit relier au hasard; $N python3 essai/relier/relier.py $c -j 4 --hasard 10 > liens/t-relier-hasard-$c.txt 2>&1; tail -5 liens/t-relier-hasard-$c.txt | cut -c1-200 >> $J
dit juste et faux; $N ./juste.sh $c $c > liens/t-juste-$c.txt 2>&1; cat liens/t-juste-$c.txt >> $J; $N ./faux.sh $c > liens/t-faux-$c.txt 2>&1; tail -1 liens/t-faux-$c.txt >> $J
dit FIN
