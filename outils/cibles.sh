#!/bin/bash
# cibles.sh <nom> : sur `workstation`, compile la bibliothèque standard de wasm32-wasip1-threads et de x86_64-pc-windows-gnu avec l'arbre de la dernière
# chaîne de final.sh, qui doit être tc/<nom>, et les pose dans cibles/<nom>/<cible>/lib. Les objets de la wasi-libc et de mingw viennent de `rustup` (cibles/objets/<cible>).
# La libstd.dll n'est pas faite (il faudrait mingw) : les programmes lient la version statique.
set -euo pipefail
nom=${1:?nom}; R=$HOME/.cache/rustc-rapide; S=$R/src/rustc-1.100.1-src; F=$R/final; D=$R/cibles; J=${J:-6}; W=wasm32-wasip1-threads; G=x86_64-pc-windows-gnu
cd $S; [ "$(git rev-parse --short=12 HEAD)" = "$(cut -d' ' -f1 $R/tc/$nom/version-source)" ] || { echo "l'arbre n'est pas celui de $nom"; exit 1; }
[ "$(git diff HEAD | wc -c)" = 0 ] || { echo "l'arbre est modifié"; exit 1; }
mkdir -p $D/outils $D/wasi/lib/$W; cp $D/objets/$W/* $D/wasi/lib/$W/
cat > $D/outils/cc-win <<X
#!/bin/sh
for a in "\$@"; do case "\$a" in -print-file-name=*) echo "$D/objets/$G/\${a#*=}"; exit;; esac; done
exec gcc "\$@"
X
# Remplace l'édition de liens de libstd.dll, qu'on jette
cat > $D/outils/ld-win <<'X'
#!/bin/sh
for a in "$@"; do case "$a" in @*) set -- "$@" $(tr '\n' ' ' < "${a#@}");; esac; done
while [ $# -gt 0 ]; do case "$1" in -o) : > "$2";; -Wl,--out-implib=*) : > "${1#*=}";; esac; shift; done
X
# Les bibliothèques d'import de Windows : celles de LLVM, comme cargo-zigbuild
printf '#!/bin/sh\nexec zig dlltool "$@"\n' > $D/outils/x86_64-w64-mingw32-dlltool
chmod +x $D/outils/*
cp $F/conf/opt.toml $F/conf/cibles.toml
cat >> $F/conf/cibles.toml <<X
[target.$W]
optimized-compiler-builtins = false
cc = "gcc"
cxx = "g++"
ar = "ar"
wasi-root = "$D/wasi"
[target.$G]
optimized-compiler-builtins = false
cc = "$D/outils/cc-win"
cxx = "g++"
ar = "ar"
linker = "$D/outils/ld-win"
X
H=$(cat $F/profils/hash)
LTO="-Ctarget-cpu=x86-64-v3 -Zdylib-lto -Clto=thin -Cembed-bitcode=yes -Cprofile-use=$F/profils/$H.profdata -Clink-args=-Wl,-q"
env PATH=$D/outils:$PATH JEMALLOC_SYS_WITH_MALLOC_CONF=narenas:2 LLVM_PROFILE_FILE=/dev/null CARGO_HOME=$R/cargo-home LD_LIBRARY_PATH=$R/llvm-ci/lib RUSTFLAGS_COMPILATEUR="$LTO" \
  nice -n 39 ionice -c3 python3 x.py build --stage 1 library --target $W,$G --config $F/conf/cibles.toml -j $J > $R/logs/cibles.log 2>&1 || { grep -aE '^error|panicked' -A8 $R/logs/cibles.log | head -40; tail -15 $R/logs/cibles.log; exit 1; }
for c in $W $G; do rm -rf $D/$nom/$c; mkdir -p $D/$nom/$c; cp -a build-opt/x86_64-unknown-linux-gnu/stage1/lib/rustlib/$c/lib $D/$nom/$c/; rm -f $D/$nom/$c/lib/std-*.dll $D/$nom/$c/lib/libstd-*.dll.a; done
grep -aE 'Compiling (rustc_|std |core )|Finished' $R/logs/cibles.log | head; du -sh $D/$nom/*; ls $D/$nom/*/lib | head -80
