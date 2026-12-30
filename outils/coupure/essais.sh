#!/bin/bash
# essais.sh <chaîne> : tous les essais courts, ensemble (chacun a ses propres dossiers), chacun avec son journal dans logs/
c=$1; cd ~/.cache/rustc-rapide; J=logs/essais-$c.log; : > $J; export P=4
dit(){ echo "$(date +%T) $*" >> $J; }
( nice -n 10 python3 essai/coupure/coupure.py $c -j 4 > logs/essai-$c.log 2>&1; dit "coupure : $(tail -n 1 logs/essai-$c.log)" ) &
( nice -n 10 python3 essai/coupure/coupure.py $c -j 2 --hasard 12 --graine 1 > logs/hasard-$c.log 2>&1; dit "hasard : $(grep -c OK logs/hasard-$c.log) suites sur 4" ) &
( nice -n 10 $HOME/.cache/rustc-rapide/faux.sh $c > logs/faux-$c.log 2>&1; dit "faux (sans suivi) : $(tail -n 1 logs/faux-$c.log)" ) &
( RUSTC_INTERFACE_USES=/tmp/uses-faux nice -n 10 $HOME/.cache/rustc-rapide/faux.sh $c > logs/faux-suivi-$c.log 2>&1; dit "faux avec suivi : $(tail -n 1 logs/faux-suivi-$c.log)" ) &
wait; dit FIN
