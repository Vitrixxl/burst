#!/bin/bash
# faux.sh <chaîne> : du code faux doit donner exactement les mêmes messages qu'avec tc/base, sans jamais planter
# -Cembed-bitcode=no, comme Cargo : sinon une bibliothèque passe toujours par LLVM et Cranelift n'est pas essayé
R=~/.cache/rustc-rapide
if [ "$1" = --un ]; then # --un <chaîne> <source> <emit> <variante>
  c=$2 f=$3 e=$4 v=$5; o=$(mktemp -d -t faux.XXXXXX); trap 'rm -rf $o' EXIT; cd $o
  for t in base $c; do
    case $v in inc) x="-Cincremental=$o/inc-$t";; opt) x=-Copt-level=2;; fils) x=; [ $t = base ] || export RUSTC_JOBS_FRONTEND=8;; *) x=;; esac
    [ $t = base ] && export LD_LIBRARY_PATH=$R/tc/base/lib || unset LD_LIBRARY_PATH; mkdir -p sortie-$t
    for tour in 1 2; do [ $v != inc ] && [ $tour = 2 ] && continue
      timeout 60 $R/tc/$t/bin/rustc --edition 2024 --crate-type lib -Cembed-bitcode=no --emit=$e --error-format=json --json=artifacts,diagnostic-rendered-ansi $x --out-dir sortie-$t $R/essai/faux/$f 2>err-$t-$tour; echo "code $?" >> err-$t-$tour; done
    cat err-$t-* | grep -v '"$message_type":"artifact"' | sed -E 's,/rustc/[0-9a-f]{40}/library,library,g' | sort > txt-$t
  done
  if grep -qE "thread 'rustc'|internal compiler error|unexpectedly panicked|^code 124" err-$c-*; then echo "PLANTE   $f ($e) $v"
  elif ! cmp -s txt-base txt-$c; then echo "DIFFÈRE  $f ($e) $v"; diff txt-base txt-$c | cut -c1-220 | head -4; else echo ok; fi
  exit
fi
cd $R/essai/faux; s=$(for f in *.rs; do for e in metadata metadata,link; do for v in simple inc opt fils; do echo "$1 $f $e $v"; done; done; done | xargs -P ${P:-6} -L 1 $R/faux.sh --un)
grep -v '^ok$' <<< "$s"; echo "$1 : $(grep -c '^ok$' <<< "$s") identiques sur $(grep -cE '^(ok$|PLANTE|DIFFÈRE)' <<< "$s")"
