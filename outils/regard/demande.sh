#!/bin/bash
# demande.sh <chaîne> <projet> [build|check] : construit avec la liste ; ajoute les corps qui manquaient et recommence
R=$HOME/.cache/rustc-rapide/regard; cd $R; m=${3:-build}; n=$2-$m; L=$R/dem-$n.log; T=$R/cibles/$n-dem; rm -rf $T; : > $L
for i in $(seq ${TOURS:-8}); do
  (cd bench/$2; env LISTE=$R/l-$n CONF=$CONF RUSTC_WRAPPER=$R/lazy.sh RUSTC=$R/tc/$1/bin/rustc RUSTFLAGS=-Clinker-features=-lld CARGO_MAGASIN=0 CARGO_SEMIS=0 CARGO_NET_OFFLINE=true CARGO_TERM_COLOR=never CARGO_TARGET_DIR=$T nice -n 19 ionice -c3 $R/tc/$1/bin/cargo $m --offline -j5 --keep-going > $L 2>&1) && { echo "tour $i : passe"; tail -1 $L; exit 0; }
  k=$(grep -aoE "missing body: .*\([0-9a-f]{20,32}\)" $L | grep -oE "\([0-9a-f]{20,32}\)" | tr -d '()' | sort -u | tee -a l-$n.sup | wc -l); echo "tour $i : $k corps manquants, $(grep -ac '^error' $L) erreurs"; [ $k = 0 ] && { grep -a "^error\|panicked" -A6 $L | cut -c1-250 | head -40; exit 1; }
  python3 listes.py j-$n cibles/$n-obs l-$n $([ $m = check ] && echo check); grep -aoE "missing body: .*" $L | sort | uniq -c | sort -rn | head -5 | cut -c1-160; rm -rf $T
done
