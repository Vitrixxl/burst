#!/bin/bash
# fige.sh <nom> : garde le compilateur stage1 et le cargo construits, sous tc/<nom>
cd ~/.cache/rustc-rapide; S=src/rustc-1.100.1-src/build/x86_64-unknown-linux-gnu; d=tc/$1; rm -rf $d; mkdir -p $d/lib/rustlib
cp -a $S/stage1/bin $d/; cp -a $S/stage1/lib/librustc_driver*.so $d/lib/; cp -L llvm-ci/lib/libLLVM.so.23.1-rust-1.100.1-stable $d/lib/; cp -a $S/stage1/lib/rustlib/x86_64-unknown-linux-gnu $d/lib/rustlib/; cp $S/stage1-tools-bin/cargo $d/bin/
$d/bin/rustc -V; $d/bin/cargo -V; du -sh $d
