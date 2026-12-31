#!/bin/bash
# complet.sh <nom> : construit la branche réunie, la fige, puis passe les suites officielles l'une après l'autre (elles partagent le même build/)
cd ~/.cache/rustc-rapide; n=$1; grep -qx 'build/' src/rustc-1.100.1-src/.git/info/exclude || echo 'build/' >> src/rustc-1.100.1-src/.git/info/exclude; J=logs/complet-$n.log; : > $J; dit(){ echo "$(date +%T) $*" >> $J; }
bash suis.sh k-$n $n compiler library src/tools/cargo >> $J 2>&1 || { dit "construction ratée"; exit 1; }
dit "construit"
for s in "ui tests/ui" "inc tests/incremental tests/codegen-units tests/mir-opt" "cargo src/tools/cargo" "unit compiler/rustc_data_structures compiler/rustc_incremental compiler/rustc_middle compiler/rustc_interface compiler/rustc_metadata compiler/rustc_span compiler/rustc_session"; do set -- $s; e=$1; shift
  # Ctrl-C rétabli : bash le fait ignorer à ce qu'il lance en arrière-plan, et un essai de Cargo en envoie un
  python3 -c 'import signal,os,sys; signal.signal(signal.SIGINT, signal.SIG_DFL); signal.pthread_sigmask(signal.SIG_SETMASK, []); os.execvp(sys.argv[1], sys.argv[1:])' nice -n 39 ./x.sh $e-$n test "$@" --stage 1 -j 9 --no-fail-fast > logs/$e-$n.suivi 2>&1; dit "$e : $(grep -a '^test result' logs/$e-$n.log | awk '{p+=$4;f+=$6;i+=$8} END {print p+0" passés, "f+0" échecs, "i+0" ignorés"}')"; done; dit FIN
