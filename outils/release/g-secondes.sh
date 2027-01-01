#!/bin/bash
# g-secondes.sh prepare|mesure [chaîne] : --release avec et sans le graphe, sur just, hub et la grosse crate.
# prepare : compile les dépendances, n'importe quand (4 fils, priorité la plus basse). mesure : au calme, 6 tâches, moins de dix minutes, et s'arrête à l'heure.
c=${2:-g26}; export PARTAGE=~/.cache/rustc-rapide/graphe; export XDG_CACHE_HOME=$PARTAGE/target/xdg-sec PHASE=$1; cd $PARTAGE; O=~/.cache/rustc-rapide/suite; [ -d $O ] || O=$PARTAGE/outils
if [ "$1" = prepare ]; then for p in just hub fleet; do JOBS=4 nice -n 19 python3 $O/g-cout.py $c $p 0 || exit 1; done; exit; fi
t=$(date +%s); uptime; export GARDE=1 JOBS=6
FIN=$((t+80)) FROID=2 python3 $O/g-cout.py $c just 3; FIN=$((t+220)) FROID=1 python3 $O/g-cout.py $c hub 3; FIN=$((t+590)) FROID=1 python3 $O/g-cout.py $c fleet 2
uptime; echo "$(($(date +%s)-t)) s"; [ -n "$ENCORE" ] || rm -rf target/cout-*-$c
