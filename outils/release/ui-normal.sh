#!/bin/bash
# ui-normal.sh : tests/ui avec ses options normales, puis tests/debuginfo
P=~/.cache/rustc-partage O=~/.cache/rustc-rapide; exec 9> $O/construction.lock; flock 9; cd $P/src/arbre; unset RUSTFLAGS; export CARGO_HOME=$O/cargo-home LD_LIBRARY_PATH=$O/llvm-ci/lib JEMALLOC_SYS_WITH_MALLOC_CONF=narenas:2
nice -n 19 ionice -c3 python3 x.py test tests/ui --stage 1 -j 6 --no-fail-fast --force-rerun --warnings warn > $P/logs/ui-normal.log 2>&1; grep -aE "^test result|^    \[" $P/logs/ui-normal.log | sort -u
