#!/bin/bash
# plante.sh <chaîne> <projet> <n> [check|build] : la dernière crate d'un vrai projet recompilée n fois à froid, incrémental vidé ; tout plantage ou blocage est gardé
R=~/.cache/rustc-rapide; cd $R/bench/$2; export RUSTC=$R/tc/$1/bin/rustc CARGO_TARGET_DIR=$R/target/plante-$1 CARGO_MAGASIN=0 CARGO_SEMIS=0 CARGO_BUILD_RUSTC_WRAPPER= RUSTFLAGS=-Clinker-features=-lld; q=${4:-check}; C="$R/tc/$1/bin/cargo $q --offline"
$C > /dev/null 2>&1 || { echo "ne se construit pas"; exit 1; }; f=$(ls src/main.rs src/lib.rs 2>/dev/null | head -1); n=0
for i in $(seq $3); do rm -rf $CARGO_TARGET_DIR/debug/incremental; touch $f; CARGO_CONTENT=0 timeout 300 $C > /tmp/plante.$$ 2>&1; c=$?; if [ $c != 0 ] || grep -q "panicked at" /tmp/plante.$$; then n=$((n+1)); echo "passage $i : code $c"; grep -a -m2 "panicked\|error" /tmp/plante.$$; fi; done; rm -rf $CARGO_TARGET_DIR /tmp/plante.$$; echo "$1 $2 $q : $3 passages, $n en échec"
