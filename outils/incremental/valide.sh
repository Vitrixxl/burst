#!/bin/bash
# valide.sh <chaîne> : fleet compilé par petites modifications successives doit donner, octet pour octet, le même rlib et le même rmeta
# qu'à froid (le rlib : le contenu de ses objets, dont le nom change à chaque session) ; et deux compilations à froid doivent être identiques.
# Le chemin des sources et celui de la cible finissent dans les fichiers produits : chaque build voit donc les mêmes, dans son propre espace de
# montage (unshare), ce qui permet aussi de les faire ensemble. RAPIDE=<dossier de travail>, J=<fils du frontal>.
export K=grosse_crate O=$(cd "$(dirname "$0")" && pwd) R=${RAPIDE:-~/.cache/rustc-rapide-inc} tc=$1; export V=$R/target/v-$tc S=$R/bench/fleet-v-$tc; export C=$V/cible; rm -rf $V $S; mkdir -p $V/{inc,froid2,cible,somme}
export CARGO_NET_OFFLINE=true RUSTC=$R/tc/$tc/bin/rustc RUSTFLAGS="-Clinker-features=-lld" CARGO_BUILD_RUSTC_WRAPPER= CARGO_TARGET_DIR=$C; [ -n "$J" ] && export RUSTC_JOBS_FRONTEND=$J
cp -r $R/bench/fleet $S; cp $S/src/routes/projects.rs $V/orig.rs # à côté des autres projets : fleet lit ../api
c() { cd $S; $R/tc/1.100.1/bin/cargo build --lib 2>&1 | grep -E '^(warning|error)' | sort | uniq -c > $V/somme/$1.msg
  for x in rlib rmeta; do f=$(find $C/debug -name "libgrosse_crate*.$x" -printf '%T@ %p\n' | sort -n | tail -1 | cut -d' ' -f2); [ -n "$f" ] || continue
    if [ $x = rlib ]; then e=$(python3 $O/objets.py $f); else e=$(sha256sum < $f | cut -c1-20); fi; echo "$1 $x $e"; [[ $1 = A-* ]] && cp --reflink=auto $f $V/somme/$1.$x; done | tee $V/somme/$1.somme; }
m() { python3 - "$S/src/routes/projects.rs" "$V/orig.rs" "$1" <<'P'
import re,sys
f,o,n=sys.argv[1:]; s=open(o).read(); m=re.search(r"\n(?:pub(?:\([a-z]+\))? )?(?:async )?fn [^\n;]*\{\n", s); p=m.end()-1
l={"0":[], "1":["1u64"], "2":["2u64"], "3":["2u64","vec![[7u8; 3]].iter().map(|x| x.len()).sum::<usize>()"], "4":["22222u64","vec![[7u8; 3]].iter().map(|x| x.len()).sum::<usize>()","3u8"]}[n]
open(f,"w").write(s[:p]+"".join("\n    std::hint::black_box("+x+");" for x in l)+s[p:])
P
}
export -f c m
m 4; c A-froid; [ -s $V/somme/A-froid.somme ] || { echo "RATÉ : la première compilation a échoué"; cat $V/somme/A-froid.msg; exit 1; }
# Les dépendances sont les mêmes pour tous ; de fleet, il ne reste rien
for d in inc froid2; do cp -a --reflink=auto $C/. $V/$d/; find $V/$d -depth \( -name "*$K*" -o -name "*${K//_/-}*" \) -exec rm -rf {} +; cp -a --reflink=auto $S $V/src-$d; done
espace() { unshare -rm bash -c "mount --bind $V/$1 $C && mount --bind $V/src-$1 $S && { $2; }"; }
espace froid2 'm 4; c A-froid2' & espace inc 'm 0; c inc0; m 1; c inc1; m 2; c inc2; m 3; c inc3; m 0; c inc4; m 4; c A-inc' & wait
grep -h error $V/somme/*.msg && { echo "RATÉ : une compilation a échoué"; exit 1; }
cmp $V/somme/A-froid.msg $V/somme/A-inc.msg && echo "messages identiques"; e=0
# Sans empreinte, c'est un échec, jamais un succès
# Le rmeta d'un build incrémental n'est pas celui d'un build à froid, avec le Rust officiel non plus : on ne compare que les deux à froid
for x in rlib rmeta; do g='A-*'; N=3; [ $x = rmeta ] && g='A-froid*' N=2; n=$(cat $V/somme/$g.somme | grep -c " $x "); u=$(cat $V/somme/$g.somme | grep " $x " | cut -d' ' -f3 | sort -u | wc -l); [ $n = $N ] && [ $u = 1 ] && echo "$x : $N empreintes identiques" || { echo "$x : DIFFÈRE ($n empreintes, $u valeurs)"; e=1; }; done
cmp -s $V/somme/A-froid.rlib $V/somme/A-inc.rlib || python3 $O/objets.py $V/somme/A-froid.rlib $V/somme/A-inc.rlib
[ $e = 0 ] && rm -f $V/somme/*.r* || echo "les fichiers restent dans $V/somme"
rm -rf $V/{inc,froid2,cible} $V/src-*; exit $e
