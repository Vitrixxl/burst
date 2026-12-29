#!/bin/bash
# figel.sh <nom> : comme fige.sh, sans cargo (celui de 1.100.1 suffit aux mesures)
cd ~/.cache/rustc-rapide-inc; S=src/rustc-1.100.1-src/build/x86_64-unknown-linux-gnu; d=tc/$1; rm -rf $d; mkdir -p $d/lib/rustlib
cp -a $S/stage1/bin $d/; cp -a $S/stage1/lib/librustc_driver*.so $d/lib/; ln -f llvm-ci/lib/libLLVM.so.23.1-rust-1.100.1-stable $d/lib/; cp -a $S/stage1/lib/rustlib/x86_64-unknown-linux-gnu $d/lib/rustlib/; [ -f $d/bin/cargo ] || ln -s ../../1.100.1/bin/cargo $d/bin/cargo
$d/bin/rustc -V; du -sh $d
