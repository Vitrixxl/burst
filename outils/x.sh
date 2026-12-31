#!/bin/sh
# x.sh <journal> <args x.py> : x.py avec le bon LLVM et son propre CARGO_HOME
R=$HOME/.cache/rustc-rapide; j=$1; shift; cd $R/src/rustc-1.100.1-src; unset RUSTFLAGS
export CARGO_HOME=$R/cargo-home LD_LIBRARY_PATH=$R/llvm-ci/lib JEMALLOC_SYS_WITH_MALLOC_CONF=narenas:2  # comme final.sh
nice -n 39 python3 x.py "$@" > $R/logs/$j.log 2>&1; c=$?; ln -sf $R/llvm-ci/lib/libLLVM.so.23.1-rust-1.100.1-stable build/x86_64-unknown-linux-gnu/stage1/lib/ 2>/dev/null
echo "code $c"; grep -aE '^(error|warning: unused)' -A6 $R/logs/$j.log | head -60; tail -n 2 $R/logs/$j.log
