#!/bin/bash
# prevoit.sh <chaîne> <projet> : la liste prévue depuis le build de développement suffit-elle en --release ? Compte les manques, tour après tour
R=$HOME/.cache/rustc-rapide/regard; cd $R; p=$2; TC=$R/tc/$1; T=/dev/shm/regard-m; L=$R/listes-$p-prevue; export CARGO_PROFILE_RELEASE_LTO=off; : > plus-p.cles
for i in 1 2 3 4 5 6; do CHANGE=debug_assertions python3 listes.py j-$p cibles/$p ids-$p.tsv $L plus-p.cles; rm -rf $T; echo "LISTES=$L" > lazy.conf
  (cd bench/$p; env CARGO_MAGASIN=0 RUSTC_WRAPPER=$R/lazy.sh RUSTC=$TC/bin/rustc RUSTFLAGS=-Clinker-features=-lld CARGO_SEMIS=0 CARGO_NET_OFFLINE=true CARGO_TERM_COLOR=never CARGO_TARGET_DIR=$T nice -n 19 $R/../compte $TC/bin/cargo build --release --offline -j5 --keep-going > $R/prevoit.log 2>&1); grep -a COMPTE prevoit.log
  grep -aoE "missing body: .*\([0-9a-f]{20,32}\)" prevoit.log | sort -u > mp.txt; [ -s mp.txt ] || break; echo "$(wc -l < mp.txt) manques :"; cut -c14-110 mp.txt | head -12
  for f in $(awk 'FNR==NR{gsub(/[()]/,"",$NF);v[$NF]=1;next} $1=="K" && ($2 in v){print FILENAME; nextfile}' mp.txt j-$p-rel/*.txt); do echo "relue en entier : $(basename $f)"; awk '$1=="K"{print $3}' $f; done | tee >(grep relue >&2) | grep -v relue >> plus-p.cles; done
rm -f lazy.conf; echo fini
