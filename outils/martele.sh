#!/bin/bash
# martele.sh <chaîne> <n> [parallèle] [check|build] : n constructions à froid du petit espace de travail ; signale tout rustc planté ou bloqué, et garde sa sortie
R=~/.cache/rustc-rapide; S=$(mktemp -d /tmp/claude-1000/martele-XXXX); cp -r $R/essai/coupure/modele $S/m; cd $S/m; mkdir $S/err; export S R q=${4:-check} CARGO_MAGASIN=0 RUSTC=$R/tc/$1/bin/rustc; [ -f /tmp/claude-1000/ouvre.so ] && export LD_PRELOAD=/tmp/claude-1000/ouvre.so
seq $2 | xargs -P ${3:-8} -I{} sh -c 'timeout 60 $0 $q --offline --target-dir $S/t-{} > $S/err/{} 2>&1; c=$?; [ $c = 0 ] && rm $S/err/{} || echo "code $c" >> $S/err/{}; rm -rf $S/t-{}' $R/tc/$1/bin/cargo
n=$(ls $S/err | wc -l); echo "$1 ${4:-check} : $2 constructions, $n en échec"; [ $n = 0 ] && rm -rf $S || { ls -d $S/err; grep -ahE "SIGSEGV|panicked|^code" $S/err/* | sort | uniq -c | head -5; }
