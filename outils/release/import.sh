#!/bin/bash
# import.sh <chaîne> <commit avant> <commit après> : ripgrep ; quels modules sont pareils avant ThinLTO et différents après l'import, et les lignes d'IR qui changent
cd ~/.cache/rustc-partage; c=$1; S=$PWD/target/ripgrep-$c-imp; L=~/.cache/rustc-rapide/llvm-ci/bin; rm -rf $S; mkdir -p $S; cp -r bench/ripgrep $S/src; cd $S/src
export RUSTC=~/.cache/rustc-partage/tc/$c/bin/rustc CARGO_TARGET_DIR=$S/t RUSTFLAGS="-Clinker-features=-lld --cap-lints=warn" CARGO_MAGASIN=0 CARGO_SEMIS=0 CARGO_BUILD_JOBS=${J:-2} CARGO_BUILD_RUSTC_WRAPPER=
for k in $2 $3; do git checkout -q -f $k; RUSTC_MODULE_CACHE_DUMP=$S/$k nice -n 19 ~/.cache/rustc-partage/tc/$c/bin/cargo build --release -q; done
cd $S; for f in $3/after\ import/rg.*.bc; do n=${f##*/}; a="$2/after import/$n"; [ -f "$a" ] || { echo "$n nouveau"; continue; }; cmp -s "$a" "$f" && continue; cmp -s $2/optimized/$n $3/optimized/$n && e=pareil || e=différent
$L/llvm-dis -o a.ll "$a"; $L/llvm-dis -o b.ll "$f"; sed -E 's/#[0-9]+|![0-9]+/N/g' a.ll > a2; sed -E 's/#[0-9]+|![0-9]+/N/g' b.ll > b2; echo "== $n avant ThinLTO $e : $(diff a.ll b.ll | grep -c '^<') lignes sur $(wc -l < a.ll) ; sans les numéros $(diff a2 b2 | grep -c '^[<>]')"; diff a2 b2 | grep '^[<>]' | head -${N:-3} | cut -c1-230; done
