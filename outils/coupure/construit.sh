#!/bin/bash
# construit.sh <nom> : construit l'arbre courant sans s'arrêter aux avertissements, montre erreurs et avertissements, fige dans tc/<nom>
cd ~/.cache/rustc-rapide; ./x.sh $1 build --stage 1 compiler library src/tools/cargo --warnings warn -j ${J:-16} > logs/$1.suivi 2>&1; head -1 logs/$1.suivi
grep -E "^(error|warning)" -A9 logs/$1.log | grep -v "^warning: build failed" | head -60 | cut -c1-220; grep -q '^code 0' logs/$1.suivi && rm -rf tc/$1 && ./fige.sh $1 | tail -1
