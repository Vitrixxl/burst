#!/bin/bash
# cargo-reprise.sh <nom> : les modules de la suite de Cargo qui dépendent de git ou de Ctrl-C, dans de bonnes conditions
cd ~/.cache/rustc-rapide; while pgrep -f 'complet.sh' > /dev/null; do sleep 2; done
grep -qx 'build/' src/rustc-1.100.1-src/.git/info/exclude || echo 'build/' >> src/rustc-1.100.1-src/.git/info/exclude
m="package:: publish build_dir alt_registry registry new:: package_message inheritable cargo_init init:: warning_override source_replacement lockfile_path git:: git_auth features credential_process weak_dep open_namespaces metadata fix:: cargo_features cargo_command cache_messages build_scripts_multiple build_analysis artifact_dep path:: death:: freshness interface"
# un programme lancé en arrière-plan par bash ignore Ctrl-C, et l'essai qui en envoie un ne finit jamais
python3 -c 'import signal,os,sys; signal.signal(signal.SIGINT, signal.SIG_DFL); signal.pthread_sigmask(signal.SIG_SETMASK, []); os.execvp(sys.argv[1], sys.argv[1:])' ./x.sh cargo2-$1 test src/tools/cargo --stage 1 -j 9 --no-fail-fast --test-args "$m" > logs/cargo2-$1.suivi 2>&1
grep -a '^test result' logs/cargo2-$1.log | sort | uniq -c | sort -rn | head -3; grep -aE '^---- \S+ stdout ----' logs/cargo2-$1.log | sort -u | head -40
