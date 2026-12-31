#!/bin/bash
# essais.sh <nom> : les essais du petit programme, à part et enchaînés, en parallèle, puis ménage
ssh archlinux "bash -c 'cd ~/.cache/rustc-rapide/meta-inc; (LONG=900 nice -n 39 timeout 70 python3 essai.py $1 > /tmp/e-$1.txt 2>&1 & SUITE=1 LONG=900 nice -n 39 timeout 70 python3 essai.py $1 > /tmp/es-$1.txt 2>&1; wait); cut -c1-600 /tmp/e-$1.txt | head -${N:-40}; echo; cut -c1-600 /tmp/es-$1.txt | head -${N:-40}; rm -rf /dev/shm/minc-* /dev/shm/compare-* rustc-ice*'"
