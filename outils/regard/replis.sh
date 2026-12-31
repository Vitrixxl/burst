#!/bin/bash
# replis.sh <chaîne> <projet> : temps vrai d'un corps manquant : la crate effacée d'un build --release complet, puis tout ce qui en dépend
R=$HOME/.cache/rustc-rapide/regard; cd $R; until [ -f suite5.fin ]; do sleep 3; done; d=$R/tc/$1; T=/dev/shm/regard-r; rm -rf $T lazy.conf; cd bench/$2
# sans RUSTC_WRAPPER vide, sccache rendrait les crates effacées au lieu de les recompiler
export RUSTC_WRAPPER= RUSTC=$d/bin/rustc RUSTFLAGS=-Clinker-features=-lld CARGO_MAGASIN=0 CARGO_SEMIS=0 CARGO_NET_OFFLINE=true CARGO_TERM_COLOR=never CARGO_TARGET_DIR=$T CARGO_PROFILE_RELEASE_LTO=off
b() { nice -n 19 $R/../compte $d/bin/cargo build --release --offline -j5 > $R/replis.log 2>&1; echo "$1 : $(grep -c Compiling $R/replis.log) crates ; $(grep -a COMPTE $R/replis.log) ; charge $(cut -d' ' -f1 /proc/loadavg)"; }
b complet; awk -v l="$(grep -a COMPTE $R/replis.log)" 'BEGIN{match(l,/cpu +[0-9.]+/); c=substr(l,RSTART+4,RLENGTH-4)+0; if(c<400){print "CPU " c " s : quelque chose a rendu des crates toutes faites"; exit 1}}' || exit 1; b rien
for x in serde_json serde_core "tokio futures-util" mime; do for i in 1 2; do $d/bin/cargo clean --release --offline $(printf -- '-p %s ' $x) > /dev/null 2>&1; b "$x"; done; done; rm -rf $T; echo fini
