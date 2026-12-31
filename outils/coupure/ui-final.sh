#!/bin/bash
# ui-final.sh <chaîne> <suite...> : les suites officielles avec un compilateur figé (PGO et BOLT compris), et non celui de build/ :
# (SANS_O=1 : sans optimisation, donc par Cranelift ; sinon les programmes exécutés passent par LLVM)
# bootstrap prépare et montre la commande de compiletest, qu'on relance en changeant de rustc et de bibliothèques
c=$1; shift; R=$HOME/.cache/rustc-rapide; S=$R/src/rustc-1.100.1-src; T=x86_64-unknown-linux-gnu; cd $S; grep -qx 'build-*/' .git/info/exclude || echo 'build-*/' >> .git/info/exclude
P=$(cat $R/final/profils/hash); O="-Ctarget-cpu=x86-64-v3 -Zdylib-lto -Clto=thin -Cembed-bitcode=yes -Cprofile-use=$R/final/profils/$P.profdata"
for s in "$@"; do n=${s##*/}${SANS_O:+-o0}
  env JEMALLOC_SYS_WITH_MALLOC_CONF=narenas:2 LLVM_PROFILE_FILE=/dev/null CARGO_HOME=$R/cargo-home LD_LIBRARY_PATH=$R/llvm-ci/lib RUSTFLAGS_COMPILATEUR="$O -Clink-args=-Wl,-q" python3 x.py test $s --stage 1 --config $R/final/conf/opt.toml -j 8 --no-fail-fast ${SANS_O:+--set rust.optimize-tests=false} -v --test-args zzz_aucun > $R/logs/uif-$n-prepare.log 2>&1
  grep -a 'compiletest' $R/logs/uif-$n-prepare.log | grep -a -- '--rustc-path' | tail -1 > $R/logs/uif-$n.cmd; [ -s $R/logs/uif-$n.cmd ] || { echo "$n : pas de commande"; tail -5 $R/logs/uif-$n-prepare.log; continue; }
  B=$S/build-opt/$T; sed -E "s,^running: ,,; s, \(failure_mode=[A-Za-z]*\)$,,; s, \"zzz_aucun\",,; s,$B/stage1([/\"]),$R/tc/$c\1,g; s,$B/test/,$B/test-$c${SANS_O:+-o0}/,g" $R/logs/uif-$n.cmd > $R/logs/uif-$n.sh
  grep -q "tc/$c/bin/rustc" $R/logs/uif-$n.sh || { echo "$n : mauvais rustc"; continue; }
  nice -n 39 bash $R/logs/uif-$n.sh > $R/logs/uif-$n.log 2>&1; r=$(grep -a '^test result' $R/logs/uif-$n.log); echo "$n : ${r:-AUCUN RÉSULTAT : $(tail -n 1 $R/logs/uif-$n.log)}"; grep -aE '^    \[' $R/logs/uif-$n.log | sort -u; done
