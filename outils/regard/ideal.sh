#!/bin/bash
# ideal.sh <chaîne> <projet> : liste parfaite pour --release (observée en --release, unie à celle de développement, complétée jusqu'à ce que tout passe), puis mesure alternée
R=$HOME/.cache/rustc-rapide/regard; cd $R; c=$1 p=$2; T=/dev/shm/regard-m; export CARGO_PROFILE_RELEASE_LTO=off; TC=$R/tc/$c; L=$R/listes-$p-ideal; J=$R/j-$p-rel
b() { rm -rf $T; : > lazy.conf; for x in "$@"; do printf '%q\n' "$x" >> lazy.conf; done; (cd bench/$p; env CARGO_MAGASIN=0 RUSTC_WRAPPER=$R/lazy.sh RUSTC=$TC/bin/rustc RUSTFLAGS=-Clinker-features=-lld CARGO_SEMIS=0 CARGO_NET_OFFLINE=true CARGO_TERM_COLOR=never CARGO_TARGET_DIR=$T nice -n 19 ionice -c3 $R/../compte $TC/bin/cargo build --release --offline -j5 --keep-going > $R/ideal.log 2>&1); echo "$(grep -a COMPTE ideal.log) ; erreurs $(grep -ac '^error' ideal.log)"; }
if [ ! -d $J ]; then rm -rf $J-local ids-$p-rel.tsv cibles/$p-rel; mkdir -p $J $J-local cibles/$p-rel/release; b JOURNAL=$J IDS=$R/ids-$p-rel.tsv; cp -r $T/release/build cibles/$p-rel/release/; fi
python3 listes.py j-$p cibles/$p ids-$p.tsv listes-$p; : > plus.cles
for i in 1 2 3 4 5 6 7 8; do python3 listes.py $J cibles/$p-rel ids-$p-rel.tsv $L listes-$p.cles plus.cles; b LISTES=$L; grep -aoE "missing body: .*\([0-9a-f]{20,32}\)" ideal.log | grep -oE "\([0-9a-f]{20,32}\)$" | tr -d '()' | sort -u > m.txt; [ -s m.txt ] || break; echo "$(wc -l < m.txt) manques"; cat $J/*.txt | awk 'NR==FNR{v[$1]=1;next} $1=="K" && ($2 in v){print $3}' m.txt - >> plus.cles; done
rm -f lazy.conf; echo fini
