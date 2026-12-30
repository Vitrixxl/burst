#!/bin/bash
# memoire.sh <cargo> <rustc> : combien de rustc en même temps selon la mémoire annoncée ? (un faux /proc/meminfo, dans un espace de montage à part)
C=$1 X=$2; cd ~/.cache/rustc-rapide/essai/coupure/modele; d=$(mktemp -d); W=$d/w; printf '#!/bin/bash\ncase " $* " in *" --crate-name ___ "*|*" -vV "*) exec "$@";; esac\necho "$(date +%%s%%N) +1" >> %s/j; "$@"; r=$?; sleep 0.4; echo "$(date +%%s%%N) -1" >> %s/j; exit $r\n' $d $d > $W; chmod +x $W
export CARGO_NET_OFFLINE=true RUSTC=$X RUSTFLAGS=-Clinker-features=-lld CARGO_BUILD_RUSTC_WRAPPER=$W CARGO_BUILD_JOBS=8; cd ~/.cache/rustc-rapide/essai/juste
essai() { : > $d/j; printf 'MemTotal: 16000000 kB\nMemAvailable: %s kB\n' $2 > $d/m; [ -n "$3" ] && (sleep $3; printf 'MemTotal: 16000000 kB\nMemAvailable: 12000000 kB\n' > $d/m) &
  s=$(date +%s%N); CARGO_TARGET_DIR=$d/t-$1 timeout 100 unshare -rm bash -c "mount --bind $d/m /proc/meminfo && $C build" > $d/s 2>&1; r=$?; echo "$1 : code $r, $(sort -n $d/j | awk '{n+=$2; if (n>m) m=n} END {print m}') rustc au plus en même temps, $(( ($(date +%s%N)-s)/1000000 )) ms"; }
essai "12 Go" 12000000; essai "1,2 Go" 1200000; essai "0,3 Go" 300000; essai "1,2 Go puis 12 Go" 1200000 2; rm -rf $d
