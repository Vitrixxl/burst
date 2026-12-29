#!/bin/bash
# enchaine.sh <nom> [cibles x.py] : attend le verrou, construit l'arbre courant et le fige sous tc/<nom> si ça a réussi
R=$HOME/.cache/rustc-rapide-inc; cd $R; n=$1; shift
while pgrep -f "rapide-inc/src/rustc-1.100.1-src/build/bootstrap" >/dev/null; do sleep 2; done
./x.sh $n build --stage 1 ${@:-library} -j 11; grep -q "Build completed successfully" logs/$n.log && ./figel.sh $n || { echo "ÉCHEC de $n"; grep -E '^error' -A9 logs/$n.log | head -80; }
