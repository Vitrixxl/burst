set -e
R=$HOME/.cache/rustc-rapide-inc; cd $R
echo "0478d9d8c0e462dfc51bc277c77dab80de8f93d83a39ad8f258bf92e6678a5ad  dl/rustc-1.100.1-src.tar.xz" | sha256sum -c
(mkdir -p dl/llvm-x && tar xJf dl/r.tar.xz -C dl/llvm-x && mkdir -p llvm-ci && cp -al dl/llvm-x/rust-dev-*/rust-dev/. llvm-ci/ ) &
(for f in cargo rustc rust-std; do tar xJf dl/$f-1.100.1-x86_64-unknown-linux-gnu.tar.xz -C dl; done
 mkdir -p tc/1.100.1; cp -al dl/rustc-1.100.1-x86_64-unknown-linux-gnu/rustc/. tc/1.100.1/; cp -al dl/cargo-1.100.1-x86_64-unknown-linux-gnu/cargo/. tc/1.100.1/; cp -al dl/rust-std-1.100.1-x86_64-unknown-linux-gnu/rust-std-x86_64-unknown-linux-gnu/. tc/1.100.1/) &
tar xJf dl/rustc-1.100.1-src.tar.xz -C src
cd src/rustc-1.100.1-src
sed -i "s#rustc-rapide-inc/#rustc-rapide-inc/#" bootstrap.toml
git init -q -b amorce .; git fetch -q $R/dl/inc.bundle incremental:incremental
git symbolic-ref HEAD refs/heads/incremental; git reset -q; git checkout -q -- compiler library src
mkdir -p build/cache/2026-10-01; cp -l $R/dl/2026-10-01/* build/cache/2026-10-01/
cd $R; sed -i "s#rustc-rapide-inc\b#rustc-rapide-inc#g; s#rustc-rapide-inc-inc#rustc-rapide-inc#g" *.sh *.py
wait; echo prêt
