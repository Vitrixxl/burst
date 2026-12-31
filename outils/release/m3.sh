#!/bin/bash
# m3.sh <chaîne> : contrôle court de la dernière réunion : positions, avertissement de l'assembleur répété, programmes identiques sans et avec LTO, puis suites
cd ~/.cache/rustc-partage; c=$1; (for x in "71 1" "72 2" "73 0"; do set -- $x; python3 outils/positions.py $c $1 6 $2 & done; wait) | grep -v pareil
d=target/asm-$c; rm -rf $d; mkdir -p $d/src; printf '[package]\nname="avert"\nversion="0.1.0"\nedition="2021"\n' > $d/Cargo.toml; printf 'fn main() { unsafe { core::arch::asm!(".warning \\"attention\\"") }; println!("{}", X); }\nconst X: u32 = 1;\n' > $d/src/main.rs
(cd $d; export RUSTC=~/.cache/rustc-partage/tc/$c/bin/rustc CARGO_BUILD_RUSTC_WRAPPER= CARGO_TARGET_DIR=$PWD/t RUSTFLAGS=-Clinker-features=-lld; for k in 1 2 3; do echo "// $k" >> src/main.rs; ~/.cache/rustc-partage/tc/$c/bin/cargo build --release 2>&1 | grep -c attention; done | tr '\n' ' '); echo "avertissements affichés"; rm -rf $d
export FROID=1 VERIF=1 COMMITS=1; NOM=v python3 outils/suite.py $c ripgrep $(ls target/ripgrep-dumps/d | sort -t- -k1,1n | cut -d- -f2 | tail -4) | cut -c1-110; NOM=lt LTO=thin python3 outils/suite.py $c ripgrep $(ls target/ripgrep-dumps/d | sort -t- -k1,1n | cut -d- -f2 | tail -2) | cut -c1-110; NOM=v python3 outils/suite.py $c hub-git 80f8395 8220b32 | cut -c1-110
bash outils/sinc.sh; bash outils/ui-normal.sh
