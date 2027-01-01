#!/bin/bash
# verifie.sh <chaînes…> : cargo check, test --no-run et build, en développement et en --release, avec et sans incrémental, d'un programme qui appelle sa bibliothèque. tests/ui ne compile qu'un fichier à la fois.
R=${RAPIDE:-$HOME/.cache/rustc-rapide}; d=$(mktemp -d -p $R); cd $d; mkdir -p a/src b/src; mal=0; printf '[workspace]\nmembers = ["a", "b"]\nresolver = "2"\n' > Cargo.toml
printf '[package]\nname = "a"\nversion = "0.1.0"\nedition = "2021"\n' > a/Cargo.toml; printf '[package]\nname = "b"\nversion = "0.1.0"\nedition = "2021"\n[dependencies]\na = { path = "../a" }\n' > b/Cargo.toml
echo 'pub fn tout() -> String { format!("{}", petit()) } #[inline] pub fn petit() -> u8 { 1 } pub fn de<T: std::fmt::Debug>(t: T) -> String { format!("{t:?}") } #[test] fn un() { assert_eq!(petit(), 1) }' > a/src/lib.rs
echo 'const N: u8 = 3; fn main() { println!("{}{}{}", a::tout(), a::petit(), a::de(N)) } #[test] fn deux() { main() }' > b/src/main.rs
for c in "$@"; do C=$R/tc/$c/bin; for i in "" 0 1; do for m in check "check --all-targets" build "test --no-run"; do for p in "" --release; do rm -rf target; env ${i:+CARGO_INCREMENTAL=$i} CARGO_HOME=$d/ch RUSTC_WRAPPER= CARGO_BUILD_RUSTC_WRAPPER= CARGO_NET_OFFLINE=true CARGO_MAGASIN=0 RUSTC=$C/rustc $C/cargo $m $p > o 2>&1 && ! grep -q '^warning' o || { echo "RATÉ  $c, $m $p, incrémental ${i:-par défaut} : $(grep -m1 -E '^(error|warning)' o)"; mal=1; }; done; done; done; [ $mal = 0 ] && echo "ok    $c : 24 commandes"; done
cd $R; rm -rf "${d:?}"; exit $mal
