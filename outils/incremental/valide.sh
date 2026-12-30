#!/bin/bash
# valide.sh <chaîne> : fleet compilé par petites modifications successives doit donner, octet pour octet, le même rlib et le même rmeta
# qu'à froid ; et deux compilations à froid doivent être identiques.
R=${RAPIDE:-~/.cache/rustc-rapide-inc}; tc=$1; cd $R; V=$R/target/v-$tc; rm -rf $V; mkdir -p $V; export CARGO_NET_OFFLINE=true RUSTC=$R/tc/$tc/bin/rustc RUSTFLAGS="-Clinker-features=-lld" CARGO_BUILD_RUSTC_WRAPPER=
[ -n "$J" ] && export RUSTC_JOBS_FRONTEND=$J
# une copie à soi, au même chemin pour tous les builds comparés
S=$R/bench/fleet-v-$tc; rm -rf $S; cp -r $R/bench/fleet $S; # à côté des autres : fleet lit ../api
 F=$S/src/routes/projects.rs; G=$S/src/lib.rs; cp $F $V/orig.rs; cd $S
c() { CARGO_TARGET_DIR=$V/$1 $R/tc/1.100.1/bin/cargo build --lib 2>&1 | grep -E '^(warning|error)' | sort | uniq -c > $V/$2.msg; find $V/$1/debug -maxdepth 6 -name 'libgrosse_crate*.r*' -newer $V/marque | xargs ls -t 2>/dev/null | head -20 > $V/$2.fichiers; for x in rlib rmeta; do f=$(grep "\.$x\$" $V/$2.fichiers | head -1); [ -n "$f" ] && sha256sum < $f | cut -c1-20 | sed "s/^/$2 $x /"; done | tee $V/$2.somme; }
m() { python3 - "$F" "$V/orig.rs" "$1" <<'P'
import re,sys
f,o,n=sys.argv[1:]; s=open(o).read(); m=re.search(r"\n(?:pub(?:\([a-z]+\))? )?(?:async )?fn [^\n;]*\{\n", s); p=m.end()-1
l={"0":[], "1":["1u64"], "2":["2u64"], "3":["2u64","vec![[7u8; 3]].iter().map(|x| x.len()).sum::<usize>()"], "4":["22222u64","vec![[7u8; 3]].iter().map(|x| x.len()).sum::<usize>()","3u8"]}[n]
open(f,"w").write(s[:p]+"".join("\n    std::hint::black_box("+x+");" for x in l)+s[p:])
P
}
touch $V/marque
m 4; c froid A-froid & c froid2 A-froid2 & wait # mêmes sources, deux dossiers : ensemble
cp -r $V/froid/debug/incremental $V/inc0 2>/dev/null
m 0; c inc 0; m 1; c inc 1; m 2; c inc 2; m 3; c inc 3; m 0; c inc 4; m 4; c inc A-inc
grep -q 'error' $V/*.msg && { echo "RATÉ : une compilation a échoué"; cat $V/*.msg | grep error | sort -u | head; exit 1; }
cmp $V/A-froid.msg $V/A-inc.msg && echo "messages identiques"
# Le bilan : sans empreinte, c'est un échec, jamais un succès
for x in rlib rmeta; do n=$(cat $V/A-*.somme | grep -c " $x "); u=$(cat $V/A-*.somme | grep " $x " | cut -d' ' -f3 | sort -u | wc -l); [ $n = 3 ] && [ $u = 1 ] && echo "$x : 3 empreintes identiques" || echo "$x : DIFFÈRE ($n empreintes, $u valeurs)"; done
