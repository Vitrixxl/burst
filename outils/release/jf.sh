#!/bin/bash
# jf.sh <chaîne> : juste.sh, faux.sh sans puis avec le cache des unités, et les positions en line-tables-only
R=~/.cache/rustc-rapide P=~/.cache/rustc-partage; c=$1; l=$R/tc/partage-$c; ln -sfn $P/tc/$c $l; cd $R; export P=${FILS:-3}
bash juste.sh partage-$c partage-$c; bash faux.sh partage-$c; RUSTC_MODULE_CACHE=/tmp/faux-cache bash faux.sh partage-$c; rm -rf /tmp/faux-cache; rm $l; rm -rf $R/target/juste-partage-$c
cd ~/.cache/rustc-partage; FLAGS=-Copt-level=s python3 outils/positions.py $c 55 10 '"line-tables-only"'
