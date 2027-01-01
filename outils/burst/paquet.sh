#!/bin/bash
# paquet.sh <dossier de la chaîne> <numéro, ex. 9> [sortie] : l'archive d'une version de burst, que Software (`pkg add Vitrixxl/burst`) sait installer et mettre à jour.
# Une seule commande dans bin/, `burst` : Software refuse à raison qu'une archive cache cargo et rustc ; c'est `burst on` qui le fait, une fois pour toutes.
set -euo pipefail
# Le dossier de l'archive ne porte pas de numéro : Software garde son nom, et les liens de `burst on` passent par lui d'une version à l'autre
ici=$(cd "$(dirname "$0")" && pwd); src=$(cd "${1:?chaîne}" && pwd); n=${2:?numéro}; out=$(realpath "${3:-.}"); nom=burst-v$n-x86_64-linux-gnu
t=$(mktemp -d -p "$out"); trap 'rm -rf "$t"' EXIT; d=$t/burst; mkdir -p "$d"/{bin,relay,toolchain}
cp -al "$src"/{bin,lib} "$d/toolchain/" 2>/dev/null || cp -a "$src"/{bin,lib} "$d/toolchain/"; [ -d "$src/libexec" ] && cp -a "$src/libexec" "$d/toolchain/"
install -m755 "$ici/burst" "$d/bin/burst"; install -m755 "$ici/relay-rustc" "$d/relay/rustc"; [ -z "${RELAIS_CARGO:-}" ] || { mkdir -p "$d/toolchain/libexec"; mv "$d/toolchain/bin/cargo" "$d/toolchain/libexec/cargo"; install -m755 "$ici/relay-cargo" "$d/toolchain/bin/cargo"; }; cp "$src/version-source" "$d/toolchain/"; printf 'burst %s, %s\n' "$n" "$("$src/bin/rustc" -V)" > "$d/VERSION"
# Les sources de la bibliothèque standard : rust-analyzer en a besoin, et rustc y montre le code dont parle une erreur. Comme le composant rust-src de rustup
mkdir -p "$d/toolchain/lib/rustlib/src/rust"; git -C "$LICENCES" archive HEAD library | tar -x -C "$d/toolchain/lib/rustlib/src/rust" --exclude='library/stdarch/intrinsics_data' --exclude='library/stdarch/crates/*gen*' --exclude='library/stdarch/crates/*verify*' --exclude='library/stdarch/crates/intrinsic-test' --exclude='library/stdarch/examples' --exclude='library/stdarch/ci' --exclude='library/backtrace/crates' --exclude='library/backtrace/ci'
for f in LICENSE-APACHE LICENSE-MIT COPYRIGHT; do [ -f "${LICENCES:?dossier des sources, pour les licences}/$f" ] && cp "$LICENCES/$f" "$d/"; done
# Aucun nom privé dans ce qui devient public, sauf library : ce sont les fichiers officiels, avec l'adresse de leurs auteurs. INTERDIT : local.interdit sans les motifs d'adresses et de clés, que Cargo et la documentation de Rust contiennent d'origine
if [ -n "${INTERDIT:-}" ]; then grep -rlaiE --exclude-dir=library -f "$INTERDIT" "$d" && { echo "REFUSÉ : noms privés"; exit 1; }; fi
tar -C "$t" --sort=name --owner=0 --group=0 --numeric-owner -cf - burst | zstd -T"${J:-4}" -"${Z:-19}" -q -f -o "$out/$nom.tar.zst"
# L'installateur (install.sh) compare ce qu'il a reçu à ce fichier, publié à côté de l'archive
(cd "$out" && sha256sum "$nom.tar.zst" > "$nom.tar.zst.sha256"); ls -l "$out/$nom.tar.zst" | awk '{print $5/1048576 " Mo", $9}'
