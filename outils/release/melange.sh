#!/bin/bash
# melange.sh <chaîne> <VAR=valeur ou -> <dossier> <nombres d'unités…> : le programme melange, chaque crate découpée comme une crate de l'espace de travail
c=$1 v=$2 o=~/.cache/rustc-partage/target/$3; shift 3; mkdir -p $o; cd ~/.cache/rustc-partage/bench/melange || exit 1; S=~/.cache/rustc-partage/target/melange-${v//[^A-Z]/}
export RUSTC=~/.cache/rustc-partage/tc/$c/bin/rustc RUSTC_WRAPPER=~/.cache/rustc-partage/outils/toutes.sh RUSTFLAGS="-Clinker-features=-lld --cap-lints=allow" CARGO_MAGASIN=0 CARGO_SEMIS=0 CARGO_BUILD_JOBS=6 CARGO_TERM_COLOR=never CARGO_INCREMENTAL=0
[ "$v" = - ] || export "$v"
for n; do rm -rf $S; CARGO_TARGET_DIR=$S nice -n 19 ~/.cache/rustc-partage/tc/$c/bin/cargo build --release --offline -q --config profile.release.codegen-units=$n 2>&1 | grep -E "^error" -A9 | head -${N:-40}; cp $S/release/melange $o/$n; done; ls $o | tr '\n' ' '; rm -rf $S /tmp/toutes-*
