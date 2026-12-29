#!/bin/bash
# apres-i0.sh : une fois les mesures i0 finies, le profil par fonction
R=$HOME/.cache/rustc-rapide-inc; cd $R; while pgrep -f "minc.py i0" >/dev/null; do sleep 2; done
N=120 PCT=0.25 ./perfinc.sh i0 /tmp/perf-i0.data const > logs/perf-i0.txt 2>&1; echo FIN >> logs/perf-i0.txt
