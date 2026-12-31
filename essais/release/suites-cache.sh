#!/bin/bash
# suites-cache.sh : tests/ui avec optimisation, débogage et 4 unités, sans puis avec le cache des unités (un même dossier pour tous) : les échecs doivent être les mêmes. Puis codegen-units et incremental.
P=~/.cache/rustc-partage O=~/.cache/rustc-rapide; exec 9> $O/construction.lock; flock 9; cd $P/src/arbre; unset RUSTFLAGS
export CARGO_HOME=$O/cargo-home LD_LIBRARY_PATH=$O/llvm-ci/lib JEMALLOC_SYS_WITH_MALLOC_CONF=narenas:2; t() { n=$1; shift; nice -n 19 ionice -c3 python3 x.py test "$@" --stage 1 -j 6 --no-fail-fast --force-rerun --warnings warn > $P/logs/ui-$n.log 2>&1; echo "== $n code $?"; grep -aE "^test result" $P/logs/ui-$n.log; grep -aE "^    \[" $P/logs/ui-$n.log | sort -u > $P/logs/ui-$n.echecs; wc -l < $P/logs/ui-$n.echecs; }
A="-Copt-level=3 -Cembed-bitcode=no -Cdebuginfo=1 -Ccodegen-units=4"; F=${F:-tests/ui}
t sans $F --compiletest-rustc-args "$A"; rm -rf /tmp/uic; mkdir /tmp/uic; export RUSTC_MODULE_CACHE=/tmp/uic RUSTC_MODULE_CACHE_LOG=/tmp/uic.txt; rm -f /tmp/uic.txt; t avec $F --compiletest-rustc-args "$A"; cut -f1,2 /tmp/uic.txt | sort | uniq -c; t encore $F --compiletest-rustc-args "$A"; cut -f1,2 /tmp/uic.txt | sort | uniq -c
diff $P/logs/ui-sans.echecs $P/logs/ui-avec.echecs && echo "mêmes échecs"; diff $P/logs/ui-sans.echecs $P/logs/ui-encore.echecs && echo "mêmes échecs, avec reprise"; unset RUSTC_MODULE_CACHE RUSTC_MODULE_CACHE_LOG; rm -rf /tmp/uic*
t autres tests/codegen-units tests/incremental
