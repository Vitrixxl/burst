#!/bin/bash
# officiels.sh <étiquette> : les essais de Cargo (freshness, check, interface) puis tests/incremental de rustc, sur l'arbre construit
cd ~/.cache/rustc-rapide; J=logs/officiels-$1.log; : > $J; dit(){ echo "$(date +%T) $*" >> $J; }
./calme.sh 60 2500 ./x.sh cargo-$1 test --stage 1 src/tools/cargo --no-fail-fast -j 8 --test-args "freshness check:: interface::" >> $J 2>&1
dit "cargo : $(grep -a '^test result' logs/cargo-$1.log | sort | uniq -c | sort -rn | head -4 | tr '\n' '|')"
./calme.sh 60 2500 ./x.sh incr-$1 test --stage 1 tests/incremental --no-fail-fast -j 8 >> $J 2>&1
dit "incremental : $(grep -a '^test result' logs/incr-$1.log | tr '\n' '|')"
dit FIN
