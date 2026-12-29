#!/bin/bash
# profmod.sh <chaîne> <modif> [build|check] [-j fils] : requêtes exécutées et leur temps propre après une modification (cible amorcée par minc.py)
R=~/.cache/rustc-rapide-inc; cd $R; o=/tmp/prof-$1-$2; rm -rf $o; mkdir -p $o
MESURE_DRAPEAUX="-Zself-profile=$o -Zself-profile-events=default" ./minc2.py $1 ${3:-build} -n 1 -j ${J:-1} $2 2>&1 | tail -1
cd $o; ls -t *.mm_profdata | tail -n +2 | xargs -r rm; for f in *.mm_profdata; do $R/src/measureme/target/release/summarize summarize --json ${f%.mm_profdata} >/dev/null; done; cd $R; python3 agrege.py $o | head -${N:-60}
