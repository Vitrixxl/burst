#!/bin/bash
# installe.sh : monte l'arbre de construction sur cette machine depuis les archives publiques et le paquet git d'ows
set -euo pipefail
R=~/.cache/rustc-rapide; cd $R/dl
C=20ddd01716a87c0fcf06ae4752d85a4abc15bcdf; T=x86_64-unknown-linux-gnu
get(){ curl -sS --retry 5 -C - -o "$1" "$2"; }
get llvm.tar.xz https://ci-artifacts.rust-lang.org/rustc-builds/$C/rust-dev-1.100.1-$T.tar.xz &
get rustc-1.100.1-$T.tar.xz https://static.rust-lang.org/dist/rustc-1.100.1-$T.tar.xz &
get cargo-1.100.1-$T.tar.xz https://static.rust-lang.org/dist/cargo-1.100.1-$T.tar.xz &
get rust-std-1.100.1-$T.tar.xz https://static.rust-lang.org/dist/rust-std-1.100.1-$T.tar.xz &
wait; while pgrep -u $USER -f 'curl -sS .*(rustc-1.100.1-src|remote-name-all)' >/dev/null; do sleep 1; done
sha256sum -c <<S
46e07882033dff2bc8fe987443c83f05997c2bfc403a0a380be647ee7257d353  llvm.tar.xz
0478d9d8c0e462dfc51bc277c77dab80de8f93d83a39ad8f258bf92e6678a5ad  rustc-1.100.1-src.tar.xz
d7674918d28093097614cd9728b6ca60db9ea3038f640f0bd1e9a4188c7568ce  cargo-1.99.0-$T.tar.xz
77171ba2a0345fdf2abc4fedda55d6de078dae7a68527c28be8c77dcc9604bd5  rustc-1.99.0-$T.tar.xz
3e58dff2d0b72196b5ea4e90536e174d400de88564a52694686b81e091169933  rust-std-1.99.0-$T.tar.xz
S
N="nice -n 39 tar --no-same-owner -xJf"
mkdir -p x-1.100.1 llvm-x $R/src/rustc-1.100.1-src/build/cache/2026-10-01
$N rustc-1.100.1-src.tar.xz -C $R/src & $N llvm.tar.xz -C llvm-x &
for a in rustc cargo rust-std; do $N $a-1.100.1-$T.tar.xz -C x-1.100.1 & done
cp *-1.99.0-$T.tar.xz $R/src/rustc-1.100.1-src/build/cache/2026-10-01/
wait
mv llvm-x/rust-dev-1.100.1-$T/rust-dev $R/llvm-ci
d=$R/tc/1.100.1; mkdir -p $d; for a in rustc/rustc cargo/cargo rust-std/rust-std-$T; do cp -a x-1.100.1/${a%%/*}-1.100.1-$T/${a#*/}/. $d/; done
$d/bin/rustc -V; $d/bin/cargo -V
cd $R/src/rustc-1.100.1-src; cp $R/bootstrap.toml .
git init -q -b vide .; git config user.name banc; git config user.email banc@localhost
git fetch -q $R/coupure.bundle coupure:coupure; git symbolic-ref HEAD refs/heads/coupure; git reset -q; git checkout -q -f coupure -- compiler library src
git status --short | grep -v '^??' | head; echo INSTALLÉ
