#!/bin/bash
# arbre.sh <nom> [commit] : met src/tranches-src au commit reçu (recu-tranches), le construit avec notre propre rustc (uni-v7) et fige la chaîne dans tranches/tc/<nom>
R=$HOME/.cache/rustc-rapide; S=$R/src/tranches-src; W=$R/tranches; mkdir -p $W/tc; cd $R/src/rustc-1.100.1-src || exit 1; [ -d $S ] || git worktree add -q --detach $S recu-tranches
[ -d $S/vendor ] || (git ls-files -o --exclude='/build/' --exclude='/build-*/' -z | tar --null -T - -cf - --exclude=__pycache__ 2>/dev/null) | tar -C $S -xf - 2>/dev/null
Z=uni-v7; [ -x $R/tc/uni-v7/bin/cargo ] && $R/tc/uni-v7/bin/rustc -V > /dev/null 2>&1 || Z=1.100.1; D=build-$Z  # notre propre rustc s'il est là, sinon l'officiel ; un dossier par départ
cd $S; git reset -q --hard ${2:-recu-tranches}; git log --oneline -1; grep -qx /$D/ $(git rev-parse --git-common-dir)/info/exclude || echo /$D/ >> $(git rev-parse --git-common-dir)/info/exclude
cat > bootstrap.toml <<Y
change-id = "ignore"
[llvm]
download-ci-llvm = false
link-shared = true
[build]
build = "x86_64-unknown-linux-gnu"
target = ["x86_64-unknown-linux-gnu"]
build-dir = "$D"
rustc = "$R/tc/$Z/bin/rustc"
cargo = "$R/tc/$Z/bin/cargo"
local-rebuild = true
python = "/usr/bin/python3"
vendor = true
locked-deps = true
docs = false
extended = true
tools = ["cargo"]
allocator = "jemalloc"
[rust]
omit-git-hash = true
channel = "stable"
codegen-units-std = 1
debuginfo-level = 0
rpath = true
lld = false
llvm-tools = false
llvm-bitcode-linker = false
codegen-backends = ["llvm", "cranelift"]
[target.x86_64-unknown-linux-gnu]
llvm-config = "$R/llvm-ci/bin/llvm-config"
linker = "$HOME/.cargo/cc-rapide"
default-linker-linux-override = "off"
Y
unset RUSTFLAGS; export CARGO_HOME=$R/cargo-home LD_LIBRARY_PATH=$R/llvm-ci/lib; t=$SECONDS; python3 x.py build --stage 1 compiler library src/tools/cargo --warnings warn -j ${J:-6} > $W/construit.log 2>&1; c=$?; echo "départ $Z, construit en $((SECONDS-t)) s, code $c"
[ $c = 0 ] || { grep -aE "^(error|.*: error:)" -A9 $W/construit.log | grep -v "cargo:warning\|warning: rustc_llvm" | head -70; tail -3 $W/construit.log; exit 1; }
B=$S/$D/x86_64-unknown-linux-gnu; L=libLLVM.so.23.1-rust-1.100.1-stable; ln -sf $R/llvm-ci/lib/$L $B/stage1/lib/; d=$W/tc/$1; rm -rf $d; mkdir -p $d/lib/rustlib; cp -a $B/stage1/bin $d/; cp -a $B/stage1/lib/librustc_driver*.so $d/lib/; ln -s $R/llvm-ci/lib/$L $d/lib/$L; cp -a $B/stage1/lib/rustlib/x86_64-unknown-linux-gnu $d/lib/rustlib/; cp $B/stage1-tools-bin/cargo $d/bin/; $d/bin/rustc -V
