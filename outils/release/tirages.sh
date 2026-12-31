#!/bin/bash
# tirages.sh <chaîne> <projet> <VAR=valeur ou -> <dossier> <nombres d'unités…> : build --release avec ces nombres d'unités, pour comparer deux règles de découpage sur plusieurs tirages. Garde les programmes.
c=$1 p=$2 v=$3 o=~/.cache/rustc-partage/target/$4; shift 4; S=~/.cache/rustc-partage/target/$p-$c-tir-${v//[^A-Z]/}; mkdir -p $o $S; cd $S; [ -d src ] || cp -r ~/.cache/rustc-partage/bench/$p src; cd src
export RUSTC=~/.cache/rustc-partage/tc/$c/bin/rustc CARGO_TARGET_DIR=$S/t RUSTFLAGS="-Clinker-features=-lld --cap-lints=warn" CARGO_MAGASIN=0 CARGO_SEMIS=0 CARGO_BUILD_JOBS=6 CARGO_TERM_COLOR=never CARGO_BUILD_RUSTC_WRAPPER=
[ "$v" = - ] || export "$v"; b=$p; [ $p = ripgrep ] && b=rg
for n; do nice -n 19 ~/.cache/rustc-partage/tc/$c/bin/cargo build --release -q --config profile.release.lto=false --config profile.release.codegen-units=$n --config 'profile.release.package."*".codegen-units=16' 2>&1 | grep -E "^error" ; cp $S/t/release/$b $o/$n; done; ls $o | wc -l
