#!/bin/bash
# juste.sh <nom> <chaîne> [VAR=valeur...] : les essais de justesse avec cette chaîne d'outils
R=~/.cache/rustc-rapide-inc; n=$1 c=$2; shift 2; cd $R/essai/juste
export CARGO_BUILD_RUSTC_WRAPPER= CARGO_NET_OFFLINE=true CARGO_TARGET_DIR=$R/target/juste-$n RUSTC=$R/tc/$c/bin/rustc RUSTFLAGS=-Clinker-features=-lld
echo "== $n"; env "$@" timeout 100 $R/tc/$c/bin/cargo test 2>&1 | grep -E '^test .*FAILED|^error|replacing with trap|signal|test result|internal compiler|panicked at' | sort | uniq -c | sort -rn | cut -c1-170 | head -12
