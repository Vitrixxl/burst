#!/bin/bash
# g-cargo.sh <chaîne> [filtres] : la suite officielle de Cargo, avec le rustc, le rustdoc et le Cargo de la chaîne. x.py test la ferait passer par le rustc de départ, pas par celui qu'on veut vérifier.
# Il faut que l'arbre du graphe soit sur la source de cette chaîne. 4 fils, Ctrl-C rétabli. CHAINE_RUSTC=<dossier> pour comparer avec un autre rustc.
c=$1; shift; unset CARGO_TERM_COLOR NO_COLOR; O=~/.cache/rustc-rapide; G=$O/graphe; B=build-v9/x86_64-unknown-linux-gnu; cd ${ARBRE:-$O/src/graphe-src}; unset RUSTFLAGS; export CARGO_HOME=$O/cargo-home JEMALLOC_SYS_WITH_MALLOC_CONF=narenas:2; mkdir -p $G/logs; T=${CHAINE_RUSTC:-$G/tc/$c}
if [ ! -x $G/tc/$c/bin/rustdoc ]; then LD_LIBRARY_PATH=$O/llvm-ci/lib python3 x.py build --stage 1 src/tools/rustdoc -j 4 --warnings warn > $G/logs/rustdoc.log 2>&1 || { tail -5 $G/logs/rustdoc.log; exit 1; }; cp -f $B/stage1/bin/rustdoc $G/tc/$c/bin/; fi
LD_LIBRARY_PATH=$O/llvm-ci/lib python3 x.py test src/tools/cargo --stage 1 -j 4 --no-fail-fast --warnings warn --test-args aucun_essai_de_ce_nom > $G/logs/cargo-construit.log 2>&1 # le programme d'essais
t=$PWD/$(grep -aoE "$B/[^ )]*/testsuite-[0-9a-f]+" $G/logs/cargo-construit.log | tail -1); [ -x $t ] || { tail -5 $G/logs/cargo-construit.log; exit 1; }
cd src/tools/cargo; export PATH=$T/bin:$PATH RUSTC=$T/bin/rustc RUSTDOC=$T/bin/rustdoc CARGO_NET_OFFLINE=true LC_ALL=C.UTF-8 CARGO_TEST_DISABLE_NIGHTLY=1 CFG_DISABLE_CROSS_TESTS=1 XDG_CACHE_HOME=$G/target/xdg-cargo RUSTC_GRAPH_FREE=3000; $T/bin/rustc -V; $T/bin/rustdoc -V
python3 -c 'import signal,os,sys; signal.signal(signal.SIGINT, signal.SIG_DFL); signal.pthread_sigmask(signal.SIG_SETMASK, []); os.execvp(sys.argv[1], sys.argv[1:])' $t --test-threads=4 "$@" > $G/logs/cargo.log 2>&1
grep -a '^test result' $G/logs/cargo.log; grep -aE '^    [a-z_:0-9]+$' $G/logs/cargo.log | sort -u | head -60
