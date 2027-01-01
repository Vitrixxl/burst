#!/bin/bash
# rang.sh <chaîne> <projets…> : vrais commits, instructions et morceaux refaits (machine partagée : les secondes ne comptent pas)
cd ~/.cache/rustc-rapide/secondes; c=$1; shift
for p; do C=$(cat commits-$p)
python3 mesure.py $c $p k$c-$p $C 2>&1 | grep -a "mur \|ÉCHEC\|rror" | cut -c1-70; done
