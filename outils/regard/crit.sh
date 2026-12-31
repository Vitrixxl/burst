#!/bin/bash
# crit.sh <chaîne> <projet> : le critère d'arrêt, magasin allumé, dossier neuf : --release sans LTO, puis check, après un build de développement
R=$HOME/.cache/rustc-rapide/regard; cd $R; c=$1 p=$2; T=/dev/shm/regard-m; M=$R/mag; export CARGO_PROFILE_RELEASE_LTO=off; TC=$R/tc/$c; L=$R/listes-$p
b() { # b <commande cargo> <magasin> [RÉGLAGE=valeur…]
  rm -rf $T; : > lazy.conf; for x in "${@:3}"; do printf '%q\n' "$x" >> lazy.conf; done
  (cd bench/$p; env CARGO_MAGASIN=$2 RUSTC_WRAPPER=$R/lazy.sh RUSTC=$TC/bin/rustc RUSTFLAGS=-Clinker-features=-lld CARGO_SEMIS=0 CARGO_NET_OFFLINE=true CARGO_TERM_COLOR=never CARGO_TARGET_DIR=$T nice -n 19 ionice -c3 $R/../compte $TC/bin/cargo $1 --offline -j5 --keep-going > $R/crit.log 2>&1); echo "$(grep -a COMPTE crit.log) ; $(grep -ac '^ *\(Compiling\|Checking\)' crit.log) crates ; erreurs $(grep -ac '^error' crit.log) ; RAM -"; }
if [ ! -d $L ]; then rm -rf j-$p j-$p-local ids-$p.tsv cibles/$p; mkdir -p j-$p j-$p-local cibles/$p/debug; echo "observation"; b build 0 JOURNAL=$R/j-$p IDS=$R/ids-$p.tsv; cp -r $T/debug/build cibles/$p/debug/; python3 listes.py j-$p cibles/$p ids-$p.tsv $L; fi
if [ ! -d $M.0 ]; then rm -rf $M; mkdir $M; echo "magasin rempli par un build de développement"; b build $M; cp -a $M $M.0; du -sm $M | cut -f1; fi
for q in "${Q:-build --release}" $Q2; do for i in $(seq ${N:-1}); do
  rm -rf $M; cp -a $M.0 $M; echo "$q, sans la liste"; b "$q" $M
  rm -rf $M; cp -a $M.0 $M; echo "$q, avec"; b "$q" $M LISTES=$L; grep -aoE "missing body: .*" crit.log | sort -u | cut -c1-100 | head -${M1:-20}
done; done; rm -f lazy.conf; rm -rf $M $T; echo fini
