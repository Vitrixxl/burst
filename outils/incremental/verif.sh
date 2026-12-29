#!/bin/bash
# verif.sh : x.py check du compilateur, erreurs seulement
cd ~/.cache/rustc-rapide-inc; ./x.sh check check ${@:-compiler} -j 11 > /dev/null; grep -E '^(error|warning)' -A9 logs/check.log | grep -v '^ *|$' | head -${N:-110}; tail -n 2 logs/check.log | cut -c1-200
