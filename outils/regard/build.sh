#!/bin/bash
# build.sh <chaîne> <projet> <build|check> <dossier cible> : à froid ; J=fils ; PERF=fichier pour profiler
R=$HOME/.cache/rustc-rapide; P=$R/dl/perf/usr; cd $R/regard/bench/$2 || exit 1; rm -rf "$4"
C="env -u LD_LIBRARY_PATH RUSTC_WRAPPER=$WRAP CARGO_BUILD_RUSTC_WRAPPER=$WRAP RUSTC=$R/tc/$1/bin/rustc RUSTFLAGS=-Clinker-features=-lld CARGO_MAGASIN=0 CARGO_SEMIS=0 CARGO_NET_OFFLINE=true CARGO_TERM_COLOR=never CARGO_TARGET_DIR=$4 $EXTRA $R/compte $R/tc/$1/bin/cargo $3 --offline -j ${J:-5}"
[ -n "$PERF" ] && C="env LD_LIBRARY_PATH=$P/lib $P/bin/perf record -q $PERFOPT -e ${EV:-instructions:u} -F ${F:-199} -o $PERF $C"
nice -n 19 ionice -c3 $C 2>&1 | grep -av "Compiling\|Checking" | tail -${N:-4}
