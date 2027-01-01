#!/bin/bash
# final.sh <nom> [branche] [étapes] : construit la version la plus rapide de notre rustc/cargo, sous tc/<nom>, sur `workstation`.
#   Étapes (toutes par défaut, dans cet ordre) : instr entraine opt cargo std bolt assemble juste
#   Lancé ailleurs que sur `workstation`, il y pousse la branche puis s'y relance.
#   Une étape déjà faite pour les mêmes entrées est sautée (tampons dans final/tampons ; REFAIRE="opt bolt" pour les refaire).
#   PROFIL=auto (défaut : garde le profil tant que compiler/ a peu changé depuis), neuf (réentraîne) ou garde.
#   J=<n> fils (défaut : 12, ou 6 si la machine est déjà prise).
set -uo pipefail
R=$HOME/.cache/rustc-rapide; S=$R/src/rustc-1.100.1-src; F=$R/final; T=x86_64-unknown-linux-gnu
CIBLES=$T,i686-unknown-linux-gnu,x86_64-unknown-linux-musl; CPU=x86-64-v3; LLVM=libLLVM.so.23.1-rust-1.100.1-stable
nom=${1:?nom}; branche=${2:-rapide}; shift; [ $# -gt 0 ] && shift; etapes=${*:-instr entraine opt cargo std bolt assemble juste}

if [ "$(uname -n)" != workstation ]; then
  g=$R/src/patch; [ -e $g/.git ] || g=$S
  git -C $g push -qf workstation:.cache/rustc-rapide/src/rustc-1.100.1-src "$branche:refs/remotes/ows/$branche" || exit 1
  rsync -a $R/{final,juste,faux}.sh $R/bench.py $R/projets.json $R/compte.c workstation:.cache/rustc-rapide/; rsync -a $F/*.py $F/*.patch workstation:.cache/rustc-rapide/final/ 2>/dev/null
  exec ssh workstation "env PROFIL='${PROFIL:-auto}' REFAIRE='${REFAIRE:-}' J='${J:-}' bash .cache/rustc-rapide/final.sh '$nom' '$branche' $etapes"
fi

mkdir -p $F/{tampons,profils,conf} $R/{logs,tc,target}; TEMPS=$F/temps-$nom.txt
exec 9> $F/verrou; flock -n 9 || { echo "final.sh tourne déjà ici"; exit 1; }
charge=$(awk '{print int($1)}' /proc/loadavg); J=${J:-}; [ -n "$J" ] || { [ $charge -ge 5 ] && J=6 || J=12; }
echo "== $nom, branche $branche, -j $J"

# --- les sources
cd $S || exit 1; unset RUSTFLAGS
if git rev-parse -q --verify ows/$branche > /dev/null; then git checkout -q -f -B "$branche" "ows/$branche" || exit 1; else git checkout -q -f "$branche" || exit 1; fi
grep -q RUSTFLAGS_COMPILATEUR src/bootstrap/src/core/builder/cargo.rs || git am -q $F/bootstrap.patch || exit 1
C=$(git rev-parse --short=12 HEAD); ARBRE=$( (git rev-parse HEAD^{tree}; git diff HEAD) | sha256sum | cut -c1-12)
# Ce dont rustc, sa std, clippy, rustdoc et rustfmt dépendent : tout sauf Cargo. Un changement de Cargo seul ne refait que lui, et l'assemblage
ARBRE_R=$( (git ls-tree -r HEAD | grep -v "	src/tools/cargo/"; git diff HEAD -- . ":!src/tools/cargo") | sha256sum | cut -c1-12)
echo "commit $C ($(git log -1 --format=%s))"

# --- outils du script
fini() { [ "$(cat $F/tampons/$1 2>/dev/null)" = "$2" ] && [[ " ${REFAIRE:-} " != *" $1 "* ]]; }
tampon() { echo "$2" > $F/tampons/$1; }
etape() { # etape <nom> <clé> <fonction>
  [[ " $etapes " == *" $1 "* ]] || return 0
  if fini $1 "$2"; then echo "$(date +%T) $1 : déjà fait"; return 0; fi
  echo "$(date +%T) $1…"; local t=$SECONDS; rm -f $F/tampons/$1
  if $3; then tampon $1 "$2"; echo "$1 $((SECONDS-t)) s (-j $J, $C)" | tee -a $TEMPS; else echo "ÉCHEC $1 après $((SECONDS-t)) s : voir $R/logs/final-$1*.log"; exit 1; fi; }
conf() { # conf <nom> <unités de compilation>
  cat > $F/conf/$1.toml <<FIN
change-id = "ignore"
[llvm]
download-ci-llvm = false
link-shared = true
static-libstdcpp = true
[build]
build = "$T"
target = ["$T"]
build-dir = "$S/build-$1"
bootstrap-cache-path = "$R/dl/stage0"
python = "/usr/bin/python3"
vendor = true
locked-deps = true
docs = false
extended = true
cargo-native-static = true
tools = ["cargo", "clippy", "rustfmt"]
allocator = "jemalloc"
[rust]
channel = "stable"
codegen-units = $2
codegen-units-std = 1
debuginfo-level = 0
remap-debuginfo = true
rpath = true
lld = false
bootstrap-override-lld = "external"
llvm-tools = false
llvm-bitcode-linker = false
codegen-backends = ["llvm", "cranelift"]
[target.$T]
llvm-config = "$R/llvm-ci/bin/llvm-config"
default-linker-linux-override = "off"
[target.i686-unknown-linux-gnu]
cc = "gcc"
cxx = "g++"
ar = "ar"
[target.x86_64-unknown-linux-musl]
cc = "musl-gcc"
cxx = "g++"
ar = "ar"
musl-root = "/usr/lib/musl"
FIN
}
x() { # x <journal> <conf> <options du compilateur> <args x.py…>
  local j=$1 c=$2 o=$3; shift 3
  env JEMALLOC_SYS_WITH_MALLOC_CONF=$MALLOC LLVM_PROFILE_FILE=/dev/null CARGO_HOME=$R/cargo-home LD_LIBRARY_PATH=$R/llvm-ci/lib RUSTFLAGS_COMPILATEUR="$o" nice -n 39 python3 x.py "$@" --config $F/conf/$c.toml -j $J --warnings warn > $R/logs/final-$j.log 2>&1
  local r=$?; [ $r = 0 ] || { grep -aE '^error' -A8 $R/logs/final-$j.log | head -40; tail -n 5 $R/logs/final-$j.log; }; return $r; }
pose() { # pose <build-dir> <chaîne> : le compilateur du stage 1, déplaçable
  local b=$S/$1/$T d=$R/tc/$2; rm -rf $d; mkdir -p $d/bin $d/lib/rustlib
  cp -a $b/stage1/bin/. $d/bin/; cp -a $b/stage1/lib/librustc_driver*.so $d/lib/; cp -L $R/llvm-ci/lib/$LLVM $d/lib/
  cp -a $b/stage1/lib/rustlib/. $d/lib/rustlib/; rm -rf $d/lib/rustlib/{src,rustc-src}
  local o; for o in cargo rustdoc cargo-clippy clippy-driver rustfmt cargo-fmt; do [ -f $b/stage1-tools-bin/$o ] && cp $b/stage1-tools-bin/$o $d/bin/; done
  [ $1 = build-opt ] && cp $S/build-cargo/$T/stage1-tools-bin/cargo $d/bin/; $d/bin/rustc -V; }
bolt() { rdock run --rm -v $R:$R -v $HOME/.cache/rustc-rapide-inc/dl:$HOME/.cache/rustc-rapide-inc/dl -w $R rustc-bolt "$@"; }

# jemalloc avec deux arènes au lieu de quatre par fil : 30 % de temps système et 25 % de défauts de page en moins, à RAM égale (micro.py).
# mimalloc 2 et 3 : 3,5 % d'instructions en moins mais 8 à 14 % de RAM en plus, écartés.
MALLOC=${MALLOC:-narenas:2}
COMPIL="compiler src/tools/clippy src/tools/rustdoc"; V3="-Ctarget-cpu=$CPU"
LTO="$V3 -Zdylib-lto -Clto=thin -Cembed-bitcode=yes"

# --- 1. rustc, Cranelift et cargo instrumentés (clippy et rustdoc non : dix minutes sur un seul fil pour presque rien)
RAW=$F/raw
GEN="$V3 -Cprofile-generate=$RAW -Cllvm-args=-vp-counters-per-site=4"
f_instr() { conf instr 1; conf cargo-instr 1; x cargo-instr cargo-instr "$GEN" build --stage 1 src/tools/cargo & local p=$!
  x instr instr "$GEN" build --stage 1 compiler library; local r=$?; wait $p && [ $r = 0 ] && pose build-instr instr && cp $S/build-cargo-instr/$T/stage1-tools-bin/cargo $R/tc/instr/bin/; }

# --- le profil : gardé tant que le compilateur a peu changé
profil_bon() { local p; p=$(cat $F/profils/commit 2>/dev/null) || return 1; [ "${PROFIL:-auto}" = garde ] && return 0; [ "${PROFIL:-auto}" = neuf ] && return 1
  git cat-file -e $p 2>/dev/null && [ "$(git diff --numstat $p -- compiler | awk '{n+=$1+$2} END {print n+0}')" -le 1500 ]; }
fusionne() { du -sh $RAW; $R/llvm-ci/bin/llvm-profdata merge -o $F/profils/neuf.profdata $RAW 2>> $R/logs/final-entraine.log || return 1
  local h; h=$(sha256sum $F/profils/neuf.profdata | cut -c1-10); mv $F/profils/neuf.profdata $F/profils/$h.profdata; echo $h > $F/profils/hash; echo $C > $F/profils/commit; rm -rf $RAW; }
# Les groupes n'ont rien en commun sur le disque, sauf hub et release, qui modifient ou lisent les mêmes sources : trois files côte à côte
f_entraine() { rm -rf $RAW; mkdir -p $RAW; export CARGO_BUILD_JOBS=$(( (J + 2) / 3 )); local L=$R/logs/final-entraine g p=() e=0; : > $L.log
  for g in "hub release" "fleet" "apps natif"; do ( for x in $g; do nice -n 39 python3 $F/entraine.py instr pgo $x > $L-$x.log 2>&1 || exit 1; done ) & p+=($!); done
  for g in "${p[@]}"; do wait $g || e=1; done; cat $L-{hub,release,fleet,apps,natif}.log >> $L.log; [ $e = 0 ] || { grep -a -A3 -E 'ÉCHEC|Error' $L.log | tail -12; return 1; }; fusionne; }
if profil_bon; then echo "profil gardé : $(cat $F/profils/hash) (pris au commit $(cat $F/profils/commit))"; else etape instr "$ARBRE" f_instr; etape entraine "$ARBRE $(cat $F/entraine.py | sha256sum | cut -c1-8)" f_entraine; fi
H=$(cat $F/profils/hash 2>/dev/null); USE="-Cprofile-use=$F/profils/$H.profdata"

# --- 2. optimisé : profil, ThinLTO, une unité par crate, x86-64-v3, et les relocations que BOLT demande
f_opt() { [ -n "$H" ] || return 1; conf opt 1; x opt opt "$LTO $USE -Clink-args=-Wl,-q" build --stage 1 $COMPIL src/tools/rustfmt; }
# cargo ne dépend pas de rustc : il se compile à côté, dans son propre dossier, pendant les longues fins à un seul fil de rustc et de clippy
f_cargo() { [ -n "$H" ] || return 1; conf cargo 1; x cargo cargo "$LTO $USE" build --stage 1 src/tools/cargo; }
etape cargo "$ARBRE $H" f_cargo & pc=$!
etape opt "$ARBRE_R $H" f_opt
wait $pc || exit 1

# --- 3. la std des trois cibles, compilée par LLVM et pour tout x86-64 : elle finit dans les programmes
f_std() { conf opt 1; x std opt "$LTO $USE -Clink-args=-Wl,-q" build --stage 1 library --target $CIBLES; }
etape std "$ARBRE_R $H" f_std

# --- 4. BOLT : librustc_driver et la dylib Cranelift : on échantillonne un entraînement, on réordonne le code
CLIF=lib/rustlib/$T/codegen-backends/librustc_codegen_cranelift-1.100.1.so
f_bolt() {
  pose build-opt opt || return 1
  ls $R/tc/opt/lib/rustlib/$T/lib/libstd-*.rlib > /dev/null || { echo "pas de std dans tc/opt"; return 1; }
  rdock image inspect rustc-bolt > /dev/null 2>&1 || rdock build -t rustc-bolt $R/bolt > $R/logs/final-bolt-image.log 2>&1 || return 1
  local d; d=$(cd $R/tc/opt && ls lib/librustc_driver-*.so); local L=$R/logs/final-bolt P=$HOME/.cache/rustc-rapide-inc/dl/perf/usr so n; : > $L.log
  # Un entraînement normal, échantillonné : la version instrumentée de rustc_driver demande plus de 16 Go à BOLT, et ralentit tout
  LD_LIBRARY_PATH=$P/lib CARGO_BUILD_JOBS=$J nice -n 39 $P/bin/perf record -q -e cycles:u -j any,u -F ${FREQ:-499} -o $F/perf.data -- python3 $F/entraine.py opt bolt > $R/logs/final-bolt-entraine.log 2>&1 \
    || { tail -5 $R/logs/final-bolt-entraine.log; return 1; }
  echo "  échantillons : $(du -h $F/perf.data | cut -f1)"
  rm -rf $R/tc/bolt; cp -a $R/tc/opt $R/tc/bolt
  for so in $d $CLIF; do n=$(basename $so .so | sed 's/-.*//')
    garde bolt sh -c "PATH=$R/bolt:/usr/lib/llvm-23/bin:\$PATH perf2bolt -p $F/perf.data -o $F/profils/$n.fdata $R/tc/opt/$so" >> $L.log 2>&1 || { tail -5 $L.log; return 1; }
    [ $(wc -l < $F/profils/$n.fdata) -gt 1000 ] || { echo "profil BOLT de $n presque vide"; return 1; }
    garde bolt llvm-bolt $R/tc/opt/$so -data $F/profils/$n.fdata -o $R/tc/bolt/$so -reorder-blocks=ext-tsp -reorder-functions=cdsort -split-functions -split-strategy=cdsplit -split-all-cold \
      -jump-tables=move -icf=all -dyno-stats >> $L.log 2>&1 || { tail -5 $L.log; return 1; }; done
  rm -f $F/perf.data; $R/tc/bolt/bin/rustc -V; }
# garde <commande> : la lance, et l'arrête si la machine n'a plus ni mémoire ni échange
garde() { "$@" & local p=$!; while kill -0 $p 2>/dev/null; do awk '/MemAvailable/{a=$2} /SwapFree/{b=$2} END {exit !(a<700000 && b<700000)}' /proc/meminfo && { echo "mémoire à bout : arrêt de BOLT"; pkill -f 'llvm-bolt|perf2bolt'; break; }; sleep 1; done; wait $p; }
etape bolt "$ARBRE_R $H $(sha256sum $F/entraine.py | cut -c1-8)" f_bolt

# --- 5. la chaîne finale
f_assemble() { local d=$R/tc/$nom b=$S/build-opt/$T/stage1/lib/rustlib c
  rm -rf $d; cp -a $R/tc/bolt $d; for c in ${CIBLES//,/ }; do mkdir -p $d/lib/rustlib/$c; rm -rf $d/lib/rustlib/$c/lib; cp -a $b/$c/lib $d/lib/rustlib/$c/ || return 1; done
  # bootstrap ne nomme « rustdoc » que la copie de stage1/bin, que la construction de la std efface
  cp $S/build-opt/$T/stage1-tools-bin/rustdoc-tool-binary $d/bin/rustdoc || return 1
  local o; for o in cargo-clippy clippy-driver rustfmt cargo-fmt; do [ -x $d/bin/$o ] || cp $S/build-opt/$T/stage1-tools-bin/$o $d/bin/ || return 1; done; cp $S/build-cargo/$T/stage1-tools-bin/cargo $d/bin/ || return 1
  mkdir -p $d/lib/rustlib/etc; cp $S/src/etc/{rust_types,gdb_load_rust_pretty_printers,gdb_lookup,gdb_providers,lldb_lookup,lldb_providers}.py $S/src/etc/lldb_commands $d/lib/rustlib/etc/ 2>/dev/null
  strip --strip-unneeded $d/bin/* || return 1
  readelf -d $d/bin/* $d/lib/librustc_driver-*.so $d/$CLIF | grep -aE 'R(UN)?PATH' | grep -v '\$ORIGIN' && { echo "un rpath n'est pas relatif"; return 1; }
  rm -rf $R/tc/.deplace; cp -a $d $R/tc/.deplace; env -u LD_LIBRARY_PATH $R/tc/.deplace/bin/rustc -vV > /dev/null && for o in cargo rustdoc clippy-driver rustfmt; do $R/tc/.deplace/bin/$o -V || return 1; done; rm -rf $R/tc/.deplace
  echo "$C $ARBRE $H" > $d/version-source; du -sh $d; }
etape assemble "$nom $ARBRE $H $(cat $F/tampons/bolt 2>/dev/null)" f_assemble

# --- 6. la justesse
f_juste() { bash $R/faux.sh $nom | tee $R/logs/final-faux.log; grep -qE 'PLANTE|DIFFÈRE' $R/logs/final-faux.log && return 1
  bash $R/juste.sh final $nom RUSTDOC=$R/tc/$nom/bin/rustdoc | tee $R/logs/final-juste.log; bash $R/juste.sh final-llvm $nom RUSTDOC=$R/tc/$nom/bin/rustdoc RUSTC_DEV_BACKEND=llvm | tee -a $R/logs/final-juste.log
  ! grep -qE 'FAILED|error|panicked|internal compiler|signal' $R/logs/final-juste.log && grep -q 'test result: ok' $R/logs/final-juste.log; }
etape juste "$nom $ARBRE $H $(cat $F/tampons/assemble 2>/dev/null)" f_juste
echo "== fini : $R/tc/$nom"; cat $TEMPS
