#!/bin/bash
# g-cargo.sh [filtres] : la suite officielle de Cargo sur l'arbre du graphe, 4 fils, Ctrl-C rétabli ; les échecs à comparer à ceux de uni7
O=~/.cache/rustc-rapide; G=$O/graphe; cd ${ARBRE:-$O/src/graphe-src}; unset RUSTFLAGS; export CARGO_HOME=$O/cargo-home LD_LIBRARY_PATH=$O/llvm-ci/lib JEMALLOC_SYS_WITH_MALLOC_CONF=narenas:2; mkdir -p $G/logs
python3 -c 'import signal,os,sys; signal.signal(signal.SIGINT, signal.SIG_DFL); signal.pthread_sigmask(signal.SIG_SETMASK, []); os.execvp(sys.argv[1], sys.argv[1:])' python3 x.py test src/tools/cargo --stage 1 -j 4 --no-fail-fast --warnings warn ${1:+--test-args "$*"} > $G/logs/cargo.log 2>&1
grep -a '^test result' $G/logs/cargo.log | awk '{p+=$4;f+=$6;i+=$8} END {print p+0" passés, "f+0" échecs, "i+0" ignorés"}'; grep -aE '^    [a-z_:0-9]+$' $G/logs/cargo.log | sort -u; tail -2 $G/logs/cargo.log | cut -c1-200
