#!/bin/sh
# profinc.sh <rustc> <cible> <dossier> [drapeaux] : profil d'une recompilation de fleet après une modification
R=$HOME/.cache/rustc-rapide-inc; rc=$1 t=$2 o=$3; shift 3; cd $R/bench/fleet
export CARGO_BUILD_RUSTC_WRAPPER= CARGO_NET_OFFLINE=true CARGO_TARGET_DIR=$t RUSTC=$rc RUSTFLAGS="-Clinker-features=-lld"
ed() { python3 - "$1" <<'P'
import sys,os
src=open(os.path.expanduser("~/.cache/rustc-rapide-inc/bench.py")).read().split("def run(")[0]; exec(src.replace("__file__","'x'"))
edit("src/routes/projects.rs", None if sys.argv[1]=="x" else int(sys.argv[1]))
P
}
b() { RUSTC_BOOTSTRAP=1 ${CARGO:-cargo} rustc --lib -- "$@" 2>&1 | grep -E '^error|Finished'; }
rm -rf $o; mkdir -p $o; ed 11; b -Zself-profile=$o -Zself-profile-events=default "$@"; ed 12; b -Zself-profile=$o -Zself-profile-events=default "$@"; rm -f $o/*; ed 13; b -Zself-profile=$o -Zself-profile-events=default "$@"; ed x
cd $o; for f in *.mm_profdata; do $R/src/measureme/target/release/summarize summarize --json ${f%.mm_profdata} >/dev/null; done; cd $R; python3 agrege.py $o | head -${N:-45}
