#!/bin/bash
# juste.sh <nom> <chaîne> [VAR=valeur...] : les essais de justesse avec cette chaîne d'outils
R=~/.cache/rustc-rapide; n=$1 c=$2; shift 2; cd $R/essai/juste
export CARGO_BUILD_RUSTC_WRAPPER= CARGO_NET_OFFLINE=true CARGO_TARGET_DIR=$R/target/juste-$n RUSTC=$R/tc/$c/bin/rustc RUSTFLAGS=-Clinker-features=-lld
echo "== $n"; env "$@" timeout 60 $R/tc/$c/bin/cargo test 2>&1 | grep -E '^test .*FAILED|^error|replacing with trap|signal|test result|internal compiler|panicked at' | sort | uniq -c | sort -rn | cut -c1-170 | head -12
# LTO : une bibliothèque sans optimisation, reprise ensuite avec -Clto. Le moteur choisi s'affiche : sans bitcode, notre chaîne doit dire cranelift
o=$CARGO_TARGET_DIR/lto; rm -rf $o; mkdir -p $o; r() { env "${v[@]}" $RUSTC $RUSTFLAGS --edition 2024 --out-dir $o -L $o "$@"; }; v=("$@" x=)
for l in fat thin; do r --crate-type rlib lto/aide.rs 2>&1 | head -5; r -Clto=$l lto/prog.rs 2>&1 | grep -a '^error' | head -3
  [ "$($o/prog 2>/dev/null)" = '42 2.25 Some("é") true' ] && echo "lto $l : ok" || echo "lto $l : FAILED"; rm -f $o/*; done
m() { RUSTC_LOG=rustc_interface::hybrid=info r --crate-type rlib "$@" lto/aide.rs 2>&1 | grep -ao 'cranelift = [a-z]*' || echo "pas de choix"; }
echo "moteur : avec bitcode, $(m) ; sans, $(m -Cembed-bitcode=no)"
# Fonctions C à arguments variables : entiers (cranelift), puis flottants (llvm), à froid et en incrémental
for x in "" "--cfg flottant"; do for i in "" "-Cincremental=$o/inc"; do for k in 1 2; do rm -f $o/variadique; r $i $x lto/variadique.rs 2>&1 | grep -a '^error' | head -2; s=$($o/variadique 2>&1 | tr '\n' '|'); done
  case "$s" in *" mot "*" z 1 2 3 "*" true|"*) [ -z "$x" ] || [[ "$s" == *"1.500 4 1e+30"* ]] && echo "variadique ${x:+flottants }${i:+incrémental }: ok" || echo "variadique $x $i : FAILED $s";; *) echo "variadique $x $i : FAILED $s";; esac; done; done; rm -rf $o/inc
