#!/bin/bash
# g-ui.sh <passages…> : tests/ui avec optimisation, débogage, 4 unités, le cache et le graphe (un même dossier pour tous, donc le graphe d'un essai sert souvent à un autre). Les échecs doivent être ceux de /tmp/ui-sans.echecs.
# passages : neuf (dossiers vides), encore (déjà remplis), verifie (chaque résultat repris est recalculé et comparé)
O=~/.cache/rustc-rapide; G=$O/graphe; cd ${ARBRE:-$O/src/graphe-src}; unset RUSTFLAGS; export CARGO_HOME=$O/cargo-home LD_LIBRARY_PATH=$O/llvm-ci/lib JEMALLOC_SYS_WITH_MALLOC_CONF=narenas:2
export RUSTC_MODULE_CACHE=$G/target/uig RUSTC_MODULE_CACHE_LOG=$G/target/uig.txt RUSTC_RELEASE_GRAPH=1 RUSTC_MODULE_CACHE_KEEP=1; mkdir -p $G/logs; A="-Copt-level=3 -Cembed-bitcode=no -Cdebuginfo=1 -Ccodegen-units=4"
for n in "$@"; do a=$A; case $n in neuf) rm -rf $G/target/uig;; verifie) a="$A -Zincremental-verify-ich";; esac; mkdir -p $G/target/uig; : > $G/target/uig.txt
  python3 x.py test ${F:-tests/ui} --stage 1 -j ${J:-6} --no-fail-fast --force-rerun --warnings warn --compiletest-rustc-args "$a" > $G/logs/ui-$n.log 2>&1; echo "== $n code $?"; grep -aE "^test result" $G/logs/ui-$n.log
  grep -aE "^    \[" $G/logs/ui-$n.log | sort -u > $G/logs/ui-$n.echecs; cut -f1,2 $G/target/uig.txt | sort | uniq -c; du -sh $G/target/uig | cut -f1; diff /tmp/ui-sans.echecs $G/logs/ui-$n.echecs > $G/logs/ui-$n.ecarts && echo "mêmes échecs" || { grep -c '^>' $G/logs/ui-$n.ecarts; head -40 $G/logs/ui-$n.ecarts; }
done; rm -f $G/target/uig.txt
