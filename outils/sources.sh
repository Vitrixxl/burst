#!/bin/bash
# sources.sh [dossier] : les sources officielles de Rust 1.100.1, vérifiées, avec une branche git par série de correctifs
set -euo pipefail
ici=$(cd "$(dirname "$0")/.." && pwd); d=${1:-$ici/sources}; v=1.100.1
s=0478d9d8c0e462dfc51bc277c77dab80de8f93d83a39ad8f258bf92e6678a5ad
[ -e "$d/rustc-$v-src/.git" ] && { echo "déjà là : $d/rustc-$v-src"; exit 1; }
mkdir -p "$d" && cd "$d"
[ -f rustc-$v-src.tar.xz ] || curl -fLO https://static.rust-lang.org/dist/rustc-$v-src.tar.xz
echo "$s  rustc-$v-src.tar.xz" | sha256sum -c && tar -xf rustc-$v-src.tar.xz && cd rustc-$v-src && git init -q -b origine
printf 'build/\nvendor/\nsrc/llvm-project/\nbootstrap.toml\n' >> .git/info/exclude
g() { git -c user.name=rustc-rapide -c user.email=rustc-rapide@localhost "$@"; }
g add -A compiler src/tools/cargo src/bootstrap library && g commit -qm "rustc $v d'origine"
# série : point de départ (branche, puis nombre de correctifs de rapide qu'elle contient)
git checkout -q -b rapide && g am -q "$ici"/patches/rapide/*.patch
while read -r serie depart; do
  [ -d "$ici/patches/$serie" ] || continue
  git checkout -q -b "$serie" "origine~0" && for p in $(ls "$ici"/patches/rapide/*.patch | head -n "$depart"); do g am -q "$p"; done
  g am -q "$ici/patches/$serie"/*.patch
done < "$ici/patches/departs"
git checkout -q -b uni origine && git apply --index "$ici/patches/uni.patch" && g commit -qm "version réunie"
git branch -v
