#!/bin/bash
# chaine.sh <journal suis> <chaîne> : attend la fin de suis.sh, puis lance essais.sh si la chaîne a été figée
cd ~/.cache/rustc-rapide; while ps -u $USER -o args | grep -q "^bash suis\.sh $1 "; do sleep 2; done
[ -x tc/$2/bin/cargo ] && exec bash essais.sh $2 || echo "$(date +%T) FIN : pas de chaîne $2" > logs/essais-$2.log
