#!/bin/bash
# cargo-suite.sh <chaîne> <arbre des sources> [fils] : la suite officielle de Cargo, compilée et jouée par la chaîne elle-même, sans x.py
R=$HOME/.cache/rustc-rapide; c=$1 S=$2 J=${3:-8}; cd $S/src/tools/cargo || exit 1; git -C $S log --oneline -1; T=$R/tc/$c; D=$R/target/cargo-$c; L=$R/logs/cargo-$c; unset RUSTFLAGS CARGO_TERM_COLOR NO_COLOR LD_LIBRARY_PATH
export CARGO_HOME=$R/cargo-home JEMALLOC_SYS_WITH_MALLOC_CONF=narenas:2 PATH=$T/bin:/usr/local/bin:/usr/bin RUSTC=$T/bin/rustc RUSTDOC=$T/bin/rustdoc
env RUSTC_WRAPPER= CARGO_BUILD_RUSTC_WRAPPER= CARGO_TARGET_DIR=$D CARGO_MAGASIN=0 CARGO_SEMIS=0 CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0 nice -n 19 cargo test --test testsuite --no-run -j $J > $L-construit.log 2>&1
t=$(grep -oE "$D/[^ )]*/testsuite-[0-9a-f]+" $L-construit.log | tail -1); [ -x "$t" ] || { tail -n 20 $L-construit.log; exit 1; }
export CARGO_NET_OFFLINE=true LC_ALL=C.UTF-8 CARGO_TEST_DISABLE_NIGHTLY=1 CFG_DISABLE_CROSS_TESTS=1 XDG_CACHE_HOME=$R/target/xdg-$c
nice -n 19 python3 -c 'import signal,os,sys; signal.signal(signal.SIGINT, signal.SIG_DFL); signal.pthread_sigmask(signal.SIG_SETMASK, []); os.execvp(sys.argv[1], sys.argv[1:])' $t --test-threads=$J > $L.log 2>&1
grep -a '^test result' $L.log; C="build::crate_library_path_env_var build_analysis::log_msg_timing_info build_dir::binary_with_release build_dir::template_workspace_path_hash_should_handle_symlink build_dir_fine_grain_locking::binary_with_release build_dir_legacy::binary_with_release build_dir_legacy::template_workspace_path_hash_should_handle_symlink git_auth::https_something_happens path::deep_dependencies_trigger_rebuild"
echo "nouveaux : $(grep -aE '^    [a-z_0-9]+::[a-z_:0-9]+$' $L.log | sort -u | grep -vxF "$(printf '    %s\n' $C)" | tr -s ' \n' ' ')"; rm -rf "${D:?}" "${XDG_CACHE_HOME:?}"
