#!/bin/bash
# lance.sh <chaîne> [args de raccord.py] : le banc de comportement en fond, 5 fils ; journal dans liens/banc-<chaîne>.txt
cd ~/.cache/rustc-rapide; c=$1; shift; D=/dev/shm/liens/petits; rm -rf $D; mkdir -p $D; nohup setsid nice -n 19 ionice -c3 taskset -c 0-4 python3 essai/raccord/raccord.py $c -j 4 --ou $D "$@" > liens/banc-$c.txt 2>&1 < /dev/null &
