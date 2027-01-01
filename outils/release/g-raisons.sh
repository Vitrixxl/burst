#!/bin/bash
# g-raisons.sh <chaîne> <projet> <fichier à modifier> : un build avec le graphe, puis une ligne vide à la fin, un commentaire au début, une ligne dans une fonction : quelles unités sont régénérées, et à cause de quoi
# PASSES=1 : les étapes de rustc de plus de 40 ms. À la fin, la place prise, par sorte de fichier.
export PARTAGE=~/.cache/rustc-rapide/graphe; cd $PARTAGE; c=$1 p=$2 f=$3; S=$PWD/target/$p-$c-r; rm -rf $S; mkdir -p $S; cp -r bench/$p $S/src; [ $p = fleet ] && ln -s $PARTAGE/bench/api $S/api; cd $S/src; T=$PARTAGE/tc/$c/bin
export RUSTC=$T/rustc CARGO_BUILD_RUSTC_WRAPPER= CARGO_MAGASIN=0 CARGO_SEMIS=0 RUSTFLAGS="-Clinker-features=-lld --cap-lints=warn" CARGO_BUILD_JOBS=6 RUSTC_RELEASE_GRAPH=1 CARGO_TARGET_DIR=$S/t
X=; [ $p = just ] && X="--config profile.release.lto=false --config profile.release.codegen-units=16"; [ -n "$PASSES" ] && export RUSTC_BOOTSTRAP=1 RUSTC_WRAPPER=$PARTAGE/outils/passes PF=$S/passes
b() { rm -rf $S/passes; mkdir $S/passes; : > $S/j; RUSTC_MODULE_CACHE_LOG=$S/j $PARTAGE/outils/compte nice -n 19 $T/cargo build --release -q $X > $S/sortie 2>&1; echo "== $1 : $(grep -a "COMPTE\|^error" $S/sortie | head -3)"; cut -f1,2 $S/j | grep -v "^changed\|^outside" | sort | uniq -c | tr '\n' ';'; echo; grep "^changed" $S/j | cut -f2 | sed -E 's/\(.*//' | sort | uniq -c | sort -rn | head -6; grep "^changed" $S/j | cut -f2 | sort | uniq -c | sort -rn | head -${N:-8} | cut -c1-200; grep "^outside" $S/j | sort | uniq -c | sort -rn | head -4
  [ -n "$PASSES" ] && [ "$1" != froid ] && for x in $(awk '/\ttotal$/ { print $2, FILENAME }' $S/passes/* | sort -rn | head -${L:-2} | cut -d' ' -f2); do echo "-- $(basename $x)"; awk '$2+0 >= 0.03' $x | sed -E 's/ +/ /g; s/rss: //'; done; true; }
b froid; echo >> $f; b "ligne vide à la fin"; sed -i '1i // un commentaire' $f; b "commentaire au début"; python3 - $f <<'P'
import re,sys
s=open(sys.argv[1]).read(); m=re.search(r"\n(?:pub(?:\([a-z]+\))? )?(?:async )?fn [^\n;]*\{\n",s); open(sys.argv[1],"w").write(s[:m.end()]+"    std::hint::black_box(77u64);\n"+s[m.end():])
P
b "une ligne dans une fonction"; echo "== place (Mo, fichiers)"; find $S/t -path "*modules-*" -type f -links -99 -printf "%i %s %f %h\n" | sort -u -k1,1 | awk '{ t="objets et modules"; if ($3 ~ /query-cache/) t="résultats des requêtes"; else if ($3 ~ /dep-graph/) t="graphe"; else if ($4 ~ /\/graph\//) t="graphe, autres"; n[t]+=1; s[t]+=$2 } END { for (t in n) print "  " s[t]/1e6, n[t], t }' | sort -rn; du -sh $S/t | cut -f1
