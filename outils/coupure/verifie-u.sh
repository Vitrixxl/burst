#!/bin/bash
# verifie-u.sh <chaîne> : comparaison exacte 1 fil / 4 fils sur tests/ui, grosse crate incrémentale contre à froid avec 4 fils, puis les essais courts avec 1 et 4 fils
cd ~/.cache/rustc-rapide; export CARGO_MAGASIN=0; c=$1; rm -f logs/verifie-$c.*
python3 essai/fils/fils.py $c -j 10 > logs/verifie-$c.fils 2>&1
( export CARGO_HOME=$PWD/cargo-fleet; J=4 RAPIDE=$PWD outils-inc/valide.sh $c > logs/verifie-$c.valide 2>&1 )
./essais-u.sh $c; echo FINI > logs/verifie-$c.fini
