#!/bin/bash
# froid.sh <chaîne> <projet> <dossier> <tours> [args cargo] : premier build avec et sans raccord, en alternance, cible effacée et disque au repos
R=$(cd "$(dirname "$0")/../.." && pwd); c=$1 p=$2 d=$3 n=$4; shift 4; mkdir -p $d; cd $p
export RUSTC=$R/tc/$c/bin/rustc CARGO_BUILD_RUSTC_WRAPPER= CARGO_NET_OFFLINE=true CARGO_MAGASIN=0 CARGO_SEMIS=0 CARGO_BUILD_JOBS=${J:-8} RUSTFLAGS=-Clinker-features=-lld CARGO_TARGET_DIR=$d/froid
[ -f $R/tc/$c/lib/libgit2.so.1.9 ] && export LD_LIBRARY_PATH=$R/tc/$c/lib
for i in $(seq $n); do for m in 0 1; do rm -rf $d/froid; sync; sleep 1; echo "raccord $m : $(CARGO_RACCORD=$m ionice -c3 taskset -c ${CPUS:-0-7} $R/compte $R/tc/$c/bin/cargo ${@:-build} 2>&1 | grep COMPTE) ; $(du -sm $d/froid | cut -f1) Mo"; done; done; rm -rf $d/froid
