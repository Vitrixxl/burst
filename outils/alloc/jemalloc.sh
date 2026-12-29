#!/bin/bash
# jemalloc.sh <chaîne> <préfixe> : variantes de construction du jemalloc de rustc, autour du librustc_driver de <chaîne> (après fait.sh)
cd ~/.cache/rustc-rapide/alloc; tc=$1 pre=${2:-a}; J=$(ls -d ../src/rustc-1.100.1-src/vendor/tikv-jemalloc-sys-0.6.1*/ | head -1); so=$(ls ../tc/$tc/lib/librustc_driver-*.so)
un() { n=$1 cf=$2; shift 2; [ -f je-$n/lib/libjemalloc_pic.a ] && return; rm -rf je-$n; cp -r $J/jemalloc je-$n; cp $J/configure/* je-$n/; chmod +x je-$n/configure; cd je-$n
 CFLAGS="$cf -fPIC" ./configure --with-version=5.3.0-1-ge13ca993e8ccb9ba9847cc330696e02839f328f7 --disable-cxx --enable-doc=no --enable-shared=no --disable-stats --with-private-namespace=_rjem_ "$@" > conf.log 2>&1 && nice make -j2 build_lib_static > make.log 2>&1 || echo "échec $n"; }
(un base -O3) & (un v3 "-O3 -march=x86-64-v3") & (un nco "-O3 -march=x86-64-v3" --disable-cache-oblivious) & wait
for n in base v3 nco; do d=../tc/$pre-je-$n; rm -rf $d; mkdir -p $d/bin; ln -s ../$tc/lib $d/lib
 gcc -O2 stub-$pre.c -Wl,--whole-archive je-$n/lib/libjemalloc_pic.a -Wl,--no-whole-archive $so -Wl,-rpath,'$ORIGIN/../lib' -Wl,--allow-shlib-undefined -Wl,--export-dynamic -lpthread -lm -o $d/bin/rustc && $d/bin/rustc -V; done
