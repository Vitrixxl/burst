# dumps.sh <chaîne> <projet> <commits…> : placement initial de chaque version, sans rien mesurer
cd ~/.cache/rustc-partage; c=$1 p=$2; shift 2; S=$PWD/target/$p-dumps; rm -rf $S; mkdir -p $S; cp -r bench/$p $S/src; i=0
for k; do git -C $S/src checkout -q -f $k; mkdir -p $S/d/$i-$k; X=; [ $p = just ] && X="--config profile.release.lto=false --config profile.release.codegen-units=16"
(cd $S/src; RUSTC_DUMP_PLACE=$S/d/$i-$k RUSTC=~/.cache/rustc-partage/tc/$c/bin/rustc CARGO_BUILD_RUSTC_WRAPPER= CARGO_TARGET_DIR=$S/t RUSTC_BOOTSTRAP=1 RUSTFLAGS="-Clinker-features=-lld --cap-lints=warn -Zhuman-readable-cgu-names" CARGO_MAGASIN=0 CARGO_SEMIS=0 CARGO_BUILD_JOBS=6 nice -n 19 ~/.cache/rustc-partage/tc/$c/bin/cargo build --release -q $X 2>&1 | tail -3)
# une crate pas refaite garde son placement
[ $i -gt 0 ] && cp -n $S/d/$((i-1))-*/* $S/d/$i-$k/ 2>/dev/null; i=$((i+1)); done
rm -f $S/d/*/build_script* 
