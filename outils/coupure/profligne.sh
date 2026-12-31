#!/bin/bash
# profligne.sh <chaîne> <modif> : temps propre et nombre d'exécutions de chaque requête pour fleet après une modification
cd ~/.cache/rustc-rapide; o=$(mktemp -d /tmp/prof-XXXX); MESURE_DRAPEAUX="-Zself-profile=$o -Zself-profile-events=default" nice -n 39 python3 minc2.py $1 build -n 1 -t m-$1 $2 | tail -1
cd $o; ls -t *.mm_profdata | tail -n +2 | xargs -r rm; for f in *.mm_profdata; do ~/.cache/rustc-rapide/summarize summarize --json ${f%.mm_profdata} > /dev/null; done; cd - > /dev/null; python3 agrege.py $o | head -${N:-34}; rm -rf $o
