#!/bin/bash
# suite.sh <journal> <nom> <fils> : construit, fige, vérifie (juste et faux ensemble)
cd ~/.cache/rustc-rapide; ./x.sh $1 build --stage 1 compiler library src/tools/cargo -j $3; tail -n 1 logs/$1.log | grep -q 'completed successfully' || { echo "construction ratée"; exit 1; }
./fige.sh $2 || exit 1; ./juste.sh $2 $2 > logs/juste-$2.log 2>&1 & $HOME/.cache/rustc-rapide/faux.sh $2 > logs/faux-$2.log 2>&1 & wait; cat logs/juste-$2.log logs/faux-$2.log
