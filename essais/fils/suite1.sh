#!/bin/bash
# suite1.sh <chaîne> <fichier de tests/ui> [fils 1] [fils 2] : une ligne de plus en tête, build incrémental contre build à froid : ce qui change dans les objets
R=~/.cache/rustc-rapide; f=$R/src/rustc-1.100.1-src/tests/ui/$2; w=$(mktemp -d /tmp/claude-1000/suite-XXXX); cd $w; ed=$(grep -oP '^//@ ?edition: ?\K\d+' $f | head -1); fl=$(grep -oP '^//@ ?compile-flags: ?\K.*' $f | tr '\n' ' ')
c(){ mkdir -p $2; RUSTC_BOOTSTRAP=1 RUSTC_JOBS_FRONTEND=$3 $R/tc/$T/bin/rustc x.rs --crate-type lib --edition ${ed:-2015} $fl -Cembed-bitcode=no -Cincremental=$1 --out-dir $2 --emit=metadata,link 2> $2/m; }; T=$1
cp $f x.rs; c inc s1 ${3:-4}; (echo "// une ligne"; cat $f) > x.rs; c inc s2 ${4:-1}; c neuf s3 1
for s in s2 s3; do mkdir $s/o; (cd $s/o; ar x ../libx.rlib; for o in *.o; do mv $o $(echo $o | sed -E 's/\.[0-9a-z]+\.rcgu\.o/.o/'); done); done
cmp s2/libx.rmeta s3/libx.rmeta && echo "rmeta identique"; diff s2/m s3/m > /dev/null && echo "messages identiques" || diff s2/m s3/m | head -12
for o in $(ls s3/o | grep '\.o$'); do cmp -s s2/o/$o s3/o/$o || { echo "objet $o"; for q in "-d --no-show-raw-insn" "--dwarf=decodedline" "--dwarf=info" "-s"; do diff <(objdump $q s2/o/$o 2>/dev/null | tail -n +4) <(objdump $q s3/o/$o 2>/dev/null | tail -n +4) > d; [ -s d ] && { echo "  [$q]"; head -8 d | cut -c1-150; }; done; }; done; echo $w
