#!/bin/bash
# juge.sh <référence> <dossiers…> : compare des programmes melange déjà construits
P=$HOME/.cache/rustc-rapide/tranches/banc; a=$1; shift; for n; do echo "== $n : $(grep -c '^cut' $P/journal-$n) unités coupées, $(awk -F'\t' '$1=="cut"{s+=$2} END{print s+0}' $P/journal-$n) morceaux ; $(stat -c %s $P/mel/$a/13 $P/mel/$n/13 | tr '\n' ' ')"; python3 $P/outils/vitesse-melange.py $P/mel $a $n | grep -v "+0.00 %   (+0.00, +0.00)" | sed 's/écart.*$//'; done
