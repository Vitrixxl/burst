#!/bin/bash
# meta.sh : ce que contiennent les métadonnées de fleet (chaîne officielle, cible target/off, sur une copie des sources)
R=$HOME/.cache/rustc-rapide-inc; rm -rf $R/target/src-meta; mkdir -p $R/target/src-meta; cp -r $R/bench/fleet $R/target/src-meta/; cd $R/target/src-meta/fleet
export CARGO_BUILD_RUSTC_WRAPPER= CARGO_NET_OFFLINE=true CARGO_TARGET_DIR=$R/target/off RUSTC=$R/tc/1.100.1/bin/rustc RUSTFLAGS="-Clinker-features=-lld" RUSTC_BOOTSTRAP=1
nice -n 5 $R/tc/1.100.1/bin/cargo rustc --lib -- -Zmeta-stats 2>&1 | grep meta-stats
