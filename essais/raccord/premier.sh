#!/bin/bash
# premier.sh <chaîne> <projet> <dossier> <tours> -- <commande cargo> : premier build avec et sans raccord, en alternant, le disque vidé avant chacun
c=$1; P=$2; D=$3; n=$4; shift 5; R=$HOME/.cache/rustc-rapide; cd $P; J=${CARGO_BUILD_JOBS:-5}
for i in $(seq $n); do for r in "" 0 0 ""; do rm -rf $D; sync; sleep 4; s=$(date +%s.%N)
env -i HOME=$HOME PATH=$PATH LD_LIBRARY_PATH=$LD_LIBRARY_PATH RUSTC=$R/tc/$c/bin/rustc CARGO_BUILD_RUSTC_WRAPPER= CARGO_NET_OFFLINE=true CARGO_MAGASIN=0 CARGO_SEMIS=0 CARGO_BUILD_JOBS=$J "RUSTFLAGS=-Clinker-features=-lld -Awarnings" CARGO_TARGET_DIR=$D CARGO_TARGET_X86_64_UNKNOWN_LINUX_GNU_LINKER=$HOME/.cargo/cc-rapide ${r:+CARGO_RACCORD=$r} nice -n 19 $R/tc/$c/bin/cargo "$@" > /dev/null 2>&1; k=$?; e=$(date +%s.%N); echo "$([ -z "$r" ] && echo avec || echo sans) $(awk "BEGIN{printf \"%.1f\", $e - $s}") s (code $k) $(cut -d' ' -f1 /proc/loadavg)"; done; done; rm -rf $D
