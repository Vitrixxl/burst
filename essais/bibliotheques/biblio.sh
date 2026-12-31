#!/bin/bash
# biblio.sh <chaîne> <coretests|alloctests> [llvm] : les essais de core et d'alloc eux-mêmes, compilés sans optimisation ; à comparer avec llvm
cd ~/.cache/rustc-rapide/essai/biblio/library; T=~/.cache/rustc-rapide/tc/$1; [ -n "$3" ] && export RUSTC_DEV_BACKEND=$3
export RUSTC=$T/bin/rustc RUSTC_BOOTSTRAP=1 CARGO_HOME=~/.cache/rustc-rapide/cargo-home-biblio CARGO_TARGET_DIR=~/.cache/rustc-rapide/target/biblio-$1-${3:-mixte} CARGO_MAGASIN=0 CARGO_SEMIS=0 RUSTFLAGS="-Awarnings"
[ -x $T/bin/cargo ] || T=~/.cache/rustc-rapide/tc/uni-v2
nice -n 39 $T/bin/cargo test -p $2 --tests -j 14 --no-fail-fast -- --skip zzz ${FILTRE} 2>&1
