#!/bin/bash
# bascule.sh active <dossier de la chaîne> | coupe | etat
# Fait passer cargo, rustc, clippy, rustfmt et rustdoc de l'utilisateur à cette chaîne, par des liens dans ~/.local/bin, donc sans root et sans toucher
# à celle de la distribution. `coupe` enlève les liens : tout redevient comme avant. RAPIDE_BIN et RAPIDE_INSTALLE changent les dossiers (essais).
set -euo pipefail
B=${RAPIDE_BIN:-$HOME/.local/bin}; I=${RAPIDE_INSTALLE:-$HOME/.local/share/rustc-rapide}; O="cargo rustc rustdoc clippy-driver cargo-clippy cargo-fmt rustfmt"
# rustc est un relais et non un lien : sccache cherche ses bibliothèques à côté du lien
notre() { if [ -L "$B/$1" ]; then case "$(readlink "$B/$1")" in "$I"/*) true;; *) false;; esac; else [ -f "$B/$1" ] && grep -q '^# relais de bascule.sh$' "$B/$1"; fi; }
etat() { if notre cargo; then echo "active : $(readlink "$B/cargo" | sed 's,/bin/cargo$,,') ; $("$B/rustc" -V)"; else echo "coupée : $(command -v cargo) ; $(rustc -V)"; fi; }
case "${1:-etat}" in
active) src=$(cd "${2:?dossier de la chaîne}" && pwd); n=$(basename "$src")
  for x in $O; do [ -x "$src/bin/$x" ] || { echo "il manque $x dans $src"; exit 1; }; if [ -e "$B/$x" ] || [ -L "$B/$x" ]; then notre $x || { echo "$B/$x existe déjà et n'est pas à nous : rien n'est changé"; exit 1; }; fi; done
  case ":$PATH:" in *":$B:"*) ;; *) echo "$B n'est pas dans le PATH : rien n'est changé"; exit 1;; esac
  mkdir -p "$B" "$I"; rm -rf "$I/$n.neuf"; cp -a "$src" "$I/$n.neuf"
  # Un vrai programme, avant de basculer
  t=$(mktemp -d); trap 'rm -rf "$t"' EXIT; mkdir "$t/src"; printf '[package]\nname = "essai"\nversion = "0.1.0"\nedition = "2024"\n[workspace]\n' > "$t/Cargo.toml"; echo 'fn main() { println!("{}", (1..=9u128).product::<u128>()) }' > "$t/src/main.rs"
  s=$(cd "$t" && RUSTC="$I/$n.neuf/bin/rustc" CARGO_TARGET_DIR="$t/target" "$I/$n.neuf/bin/cargo" run -q --offline) && [ "$s" = 362880 ] || { echo "la chaîne ne marche pas ici : rien n'est changé"; rm -rf "$I/$n.neuf"; exit 1; }
  rm -rf "$I/$n"; mv "$I/$n.neuf" "$I/$n"; for x in $O; do ln -sfn "$I/$n/bin/$x" "$B/$x"; done; rm "$B/rustc"; printf '#!/bin/sh\n# relais de bascule.sh\nexec "%s" "$@"\n' "$I/$n/bin/rustc" > "$B/rustc"; chmod +x "$B/rustc"; hash -r; etat;;
coupe) for x in $O; do if notre $x; then rm "$B/$x"; fi; done; hash -r; etat; echo "La chaîne reste dans $I ($(du -sh "$I" 2>/dev/null | cut -f1)), à effacer si elle ne sert plus.";;
etat) etat;;
*) sed -n 2,4p "$0"; exit 1;;
esac
