#!/bin/bash
# g-serie.sh <chaîne> <fichiers|histoires|positions|blocages> : une part de la série ciblée ; les parts sont indépendantes et peuvent tourner ensemble (4 fils chacune). GRAINE= pour d'autres tirages
c=$1 g=${GRAINE:-90}; export PARTAGE=~/.cache/rustc-rapide/graphe; export XDG_CACHE_HOME=$PARTAGE/target/xdg-$2; cd $PARTAGE; e=0
va() { n=$1; shift; t=$SECONDS; "$@" > logs/$c-$n.txt 2>&1; r=$?; [ $r = 0 ] || e=1; echo "== $n : code $r, $((SECONDS-t)) s"; grep -v pareil logs/$c-$n.txt | tail -n ${L:-2} | cut -c1-420; }; mkdir -p logs
case $2 in
fichiers) va colonne python3 outils/g-colonne.py $c; va avert python3 outils/g-avert.py $c; va conflits python3 outils/g-conflits.py $c 25 4 $g; va bit python3 outils/g-bit.py $c 130 $g; va limites python3 outils/g-limites.py $c;;
histoires) va ripgrep python3 outils/historique.py $c ripgrep $((g+1)) 10 3860ead 4065a9e 96cc4fb 13e0244 109c400 b7ff405
  DEBUG=1 va just python3 outils/historique.py $c just $((g+2)) 8 $(git -C bench/just log --format=%h -n 6 | tac)
  va hub-git python3 outils/historique.py $c hub-git $((g+3)) 5 1b259f5 80f8395 0d441e8;;
positions) for x in "1 1" "2 2" "3 0"; do set -- $x; GRAPHE=1 va positions-$1 python3 outils/positions.py $c $1 8 $2; done; FILS=2 GRAPHE=1 va pannes python3 outils/pannes.py $c; rm -rf target/positions-* target/pannes-*;;
blocages) va blocage-rustc python3 outils/g-blocage.py $c ${DUREE:-600} $g 2 rustc; va blocage-cargo python3 outils/g-blocage.py $c ${DUREE:-600} $((g+1)) 2 cargo;;
esac; rm -rf $XDG_CACHE_HOME; exit $e
