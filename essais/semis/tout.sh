#!/bin/bash
# tout.sh <chaîne> : tous les essais courts, en trois lots qui se suivent (la machine est partagée) ; bilan dans logs/tout-<chaîne>.log
R=~/.cache/rustc-rapide-inc; cd $R; c=$1; J=logs/tout-$c.log; : > $J; dit(){ echo "$(date +%T) $*" >> $J; }; export P=4
( nice -n 39 ./juste.sh $c-clif $c > logs/juste-$c.log 2>&1; dit "juste (Cranelift) : $(grep -E 'test result|lto|moteur|FAILED|error' logs/juste-$c.log | tr '\n' ' ' | cut -c1-400)" ) &
( nice -n 39 $R/faux.sh $c > logs/faux-$c.log 2>&1; dit "faux : $(tail -n 1 logs/faux-$c.log)"; RUSTC_INTERFACE_USES=/tmp/uses-faux-semis nice -n 39 $R/faux.sh $c > logs/faux-suivi-$c.log 2>&1; dit "faux avec suivi : $(tail -n 1 logs/faux-suivi-$c.log)" ) &
wait
nice -n 39 python3 essai/semis/semis.py $c -j 6 --fils 2 > logs/semis-$c.log 2>&1; dit "semis : $(tail -n 1 logs/semis-$c.log)"
nice -n 39 python3 essai/coupure/coupure.py $c -j 6 > logs/coupure-$c.log 2>&1; dit "coupure : $(tail -n 1 logs/coupure-$c.log)"
nice -n 39 python3 essai/coupure/coupure.py $c -j 4 --hasard 12 --graine 1 > logs/hasard-$c.log 2>&1; dit "hasard : $(grep -c OK logs/hasard-$c.log) suites sur 4"
dit FIN
