#!/bin/bash
# amorce.sh <chaîne> <cible> : compile les dépendances de fleet une fois
R=$HOME/.cache/rustc-rapide-inc; cd $R/bench/fleet
export CARGO_BUILD_RUSTC_WRAPPER= CARGO_NET_OFFLINE=true CARGO_TARGET_DIR=$2 RUSTC=$R/tc/$1/bin/rustc RUSTFLAGS="-Clinker-features=-lld"
nice -n 15 $R/tc/$1/bin/cargo build --lib ${@:3}
