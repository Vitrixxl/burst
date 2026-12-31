#!/bin/bash
# phases.sh <chaîne> <projet> [build|check] : build à froid de bench/<projet>, temps propre de chaque étape de rustc, toutes crates ensemble
cd ~/.cache/rustc-rapide; R=$PWD o=$(mktemp -d /tmp/phases-XXXX); W=$o/w.sh; t=$1 p=$2 c=${3:-build}; T=$R/target/phases; rm -rf $T
printf '#!/bin/bash\ncase " $* " in *" --crate-name ___ "*|*" -vV "*|*" --version "*) exec "$@";; esac; exec "$@" -Zself-profile=%s/p -Zself-profile-events=default\n' $o > $W; chmod +x $W; mkdir $o/p
cd $R/bench/$p
printf '#!/bin/bash\nexec %s %s/tc/%s/bin/rustc "$@"\n' $W $R $t > $W.rustc; chmod +x $W.rustc
TIMEFORMAT="%R s, cpu %U+%S"; time env RUSTC_WRAPPER= CARGO_BUILD_RUSTC_WRAPPER= RUSTC=$W.rustc RUSTC_BOOTSTRAP=1 CARGO_TARGET_DIR=$T nice -n 39 $R/tc/$t/bin/cargo $c --offline -j ${J:-10} 2>&1 | tail -3
cd $o/p; ls *.mm_profdata | sed 's/.mm_profdata//' | xargs -P 8 -I{} $R/summarize summarize --json {} > /dev/null 2>&1; cd $R; python3 agrege.py $o/p > logs/phases-$p-$t.txt; head -${N:-62} logs/phases-$p-$t.txt; rm -rf $o $T
