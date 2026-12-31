#!/bin/bash
# suite-liens.sh <journal> <chemins…> : une suite officielle avec les programmes corrigés et comparés (RUSTC_RACCORD_ALL, _CHECK), sans optimisation, sur l'arbre commun, sous le verrou ; à lancer sur archlinux
R=$HOME/.cache/rustc-rapide; j=$1; shift; cd $R/src/rustc-1.100.1-src; unset RUSTFLAGS; export CARGO_HOME=$R/cargo-home LD_LIBRARY_PATH=$R/llvm-ci/lib JEMALLOC_SYS_WITH_MALLOC_CONF=narenas:2
exec 9> $R/construction.lock; flock 9; date; E=$R/target/etats-$j; rm -rf $E $R/liens/raccord-$j.log; mkdir -p $E; ln -sf $R/llvm-ci/lib/libLLVM.so.23.1-rust-1.100.1-stable build/x86_64-unknown-linux-gnu/stage1/lib/
case "$*" in *run-make*) export PATH=$R/essai/raccord/bin:$PATH;; esac
env ${SANS:-RUSTC_RACCORD_ALL=$E RUSTC_RACCORD_CHECK=1} CARGO_RACCORD_LOG=$R/liens/raccord-$j.log nice -n 19 ionice -c3 python3 x.py test "$@" --stage 1 -j 5 --no-fail-fast --warnings warn --set rust.optimize-tests=false ${PLUS:-} > $R/logs/$j.log 2>&1; c=$?; date
echo "$j : code $c ; $(grep -a '^test result' $R/logs/$j.log | awk '{p+=$4;f+=$6;i+=$8} END {print p+0" passés, "f+0" échecs, "i+0" ignorés"}')"; grep -a "^    \[.*\] tests" $R/logs/$j.log | sort -u | head -30
echo "raccord : $(grep -c '	patched	' $R/liens/raccord-$j.log) corrigés, $(grep -c '	linked	' $R/liens/raccord-$j.log) reliés, $(grep -c '	same	' $R/liens/raccord-$j.log) comparés justes, $(grep -c 'DIFFERENT\|NOT CHECKED' $R/liens/raccord-$j.log) écarts"; grep '	linked	' $R/liens/raccord-$j.log | cut -f3 | sed 's/_R[A-Za-z0-9_]*/…/g' | sort | uniq -c | sort -rn | head -12; rm -rf $E; echo "code $c"
