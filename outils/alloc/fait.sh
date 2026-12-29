#!/bin/bash
# fait.sh <chaîne> : pour chaque allocateur, tc/a-<alloc>/bin/rustc, un lanceur autour du librustc_driver de <chaîne>
cd ~/.cache/rustc-rapide/alloc; tc=$1; pre=${2:-a}; M=../src/rustc-1.100.1-src/vendor/libmimalloc-sys-0.1.49/c_src/mimalloc
so=$(ls ../tc/$tc/lib/librustc_driver-*.so); sym=$(nm -D $so | grep -oE '_RNvCs[A-Za-z0-9]+_17rustc_driver_impl4main$' | head -1)
echo "extern unsigned char $sym(void); int main(void){ return $sym(); }" > stub-$pre.c
C="gcc -O3 -DNDEBUG -DMI_BUILD_RELEASE -DMI_MALLOC_OVERRIDE -DMI_DEBUG=0 -fno-builtin-malloc -ftls-model=initial-exec -fvisibility=hidden -march=x86-64-v3 -w -c"
[ -f mi2.o ] || $C -I$M/v2/include $M/v2/src/static.c -o mi2.o & [ -f mi3.o ] || $C -I$M/v3/include $M/v3/src/static.c -o mi3.o & wait
for v in sys mi2 mi3; do d=../tc/$pre-$v; rm -rf $d; mkdir -p $d/bin; ln -s ../$tc/lib $d/lib; o=; [ $v = sys ] || o=$v.o
 gcc -O2 stub-$pre.c $o $so -Wl,-rpath,'$ORIGIN/../lib' -Wl,--allow-shlib-undefined -Wl,--export-dynamic -lpthread -o $d/bin/rustc && $d/bin/rustc -V; ln -sf ../../$tc/bin/cargo $d/bin/cargo; done
