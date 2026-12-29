#!/bin/bash
# suite.sh <journal> <nom> <fils> : construit, fige, vérifie (juste + faux)
cd ~/.cache/rustc-rapide; ./x.sh $1 build --stage 1 compiler library src/tools/cargo -j $3; tail -n 1 logs/$1.log | grep -q 'completed successfully' || { echo "construction ratée"; exit 1; }
./fige.sh $2 && ./juste.sh $2 $2 && ./faux.sh $2
