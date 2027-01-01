#!/bin/bash
# g-corpus.sh <chaîne> <modes…> : corpus.py (tout tests/ui compilé comme Cargo) avec une chaîne de graphe/tc, 4 fils ; release-graphe compile deux fois à travers le cache et le graphe
R=~/.cache/rustc-rapide; c=$1; shift; rm -rf $R/tc/$c; cp -al $R/graphe/tc/$c $R/tc/$c; A=$R/src/graphe-src; [ -d $A/tests/ui ] || A=~/.cache/rustc-partage/src/arbre; mkdir -p $R/graphe/logs
rm -rf $R/tc/$c/lib/rustlib/src; ref=1.100.1
# Comme sur ows : l'officiel sans les sources de std, sinon tous les messages qui en montrent une ligne diffèrent
if [ -d $R/tc/1.100.1/lib/rustlib/src ]; then ref=off-nu; [ -x $R/tc/off-nu/bin/rustc ] || { mkdir -p $R/tc/off-nu; cp -al $R/tc/1.100.1/. $R/tc/off-nu/; rm -rf $R/tc/off-nu/lib/rustlib/src; }; fi
for m in "$@"; do f=$R/graphe/logs/corpus-$c-$m.txt; [ -n "$RESTE" ] && { mv $f $f.avant; export LISTE=$f.avant; } || unset LISTE; python3 $R/graphe/outils/corpus.py $c --ref $ref -j 4 --mode $m --source $A/tests/ui > $R/graphe/logs/corpus-$c-$m.txt 2>&1; echo "== $m code $?"; grep -a "^traversé\|^$c " $R/graphe/logs/corpus-$c-$m.txt; done
