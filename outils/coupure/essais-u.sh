#!/bin/bash
# essais-u.sh <chaîne> : tous les essais courts, avec 1 fil puis avec le frontal spéculatif (4 fils)
cd ~/.cache/rustc-rapide; export CARGO_MAGASIN=0; c=$1; ./juste.sh $c $c > logs/juste-$c.log 2>&1; ./essais.sh $c > /dev/null 2>&1; cp logs/essais-$c.log logs/essais-$c-1.log
export RUSTC_JOBS_FRONTEND=4; ./juste.sh $c $c > logs/juste-$c-4.log 2>&1; ./essais.sh $c > /dev/null 2>&1; cp logs/essais-$c.log logs/essais-$c-4.log; echo FINI > logs/essais-$c-fini
