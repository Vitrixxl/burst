#!/bin/bash
# tout.sh <chaîne> : les vrais commits de trois projets avec le cache des unités, puis quatre modifications de hub et de la grosse crate, avec et sans
cd ~/.cache/rustc-partage; c=$1; v() { ls target/$1-dumps/d | sort -t- -k1,1n | cut -d- -f2; }
[ -n "$SUITE" ] || { echo "== hub-git avec"; NOM=g FROID=1 COMMITS=1 python3 outils/suite.py $c hub-git 80f8395 0d441e8 78a6486 8220b32 ac81ef2 d1e290a e860cdb db2e7fc dfe7bdc 79e701f edec678 34dff46
for p in ripgrep just; do echo "== $p avec"; NOM=c FROID=1 COMMITS=1 python3 outils/suite.py $c $p $(v $p); done; }
for p in fleet hub; do echo "== $p modifs avec"; NOM=c FROID=1 python3 outils/suite.py $c $p C E F R; echo "== $p modifs sans"; NOM=n SANS=1 FROID=1 python3 outils/suite.py $c $p C E F R; done
