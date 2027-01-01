#!/bin/bash
# essai.sh <ancienne chaîne> <nouvelle chaîne> : installer, activer, mettre à jour, revenir, couper, supprimer, comme Software le fait, dans un dossier personnel jetable.
# sccache est allumé, avec le même serveur d'un bout à l'autre : il ne doit jamais rendre ce qu'une autre version a compilé.
set -uo pipefail
ici=$(cd "$(dirname "$0")" && pwd); A=$(cd "$1" && pwd); B=$(cd "$2" && pwd); S=$(command -v sccache || echo ~/.local/bin/sccache); O=$(mktemp -d -p "${OU:-$HOME/.cache}" burst-essai-XXXX); mal=0
export HOME=$O/h SCCACHE_DIR=$O/sc SCCACHE_SERVER_UDS=$O/sc.sock CARGO_NET_OFFLINE=true PATH="$O/h/.local/bin:/usr/local/bin:/usr/bin"; unset RUSTC CARGO_HOME RUSTC_WRAPPER CARGO_TARGET_DIR RUSTUP_HOME
trap '"$S" --stop-server > /dev/null 2>&1; rm -rf "$O"' EXIT; P=$HOME/.local/share/apps/burst; mkdir -p "$P" "$HOME/.local/bin" "$HOME/.cargo"
dit() { if [ "$1" = 0 ]; then echo "ok    $2"; else echo "RATÉ  $2"; mal=1; fi; }
# rangé comme Software le fait : apps/burst/<version>/burst/…
pose() { d=$P/$1/burst; mkdir -p "$d"/{bin,relay,toolchain}; cp -al "$2"/{bin,lib} "$d/toolchain/" 2>/dev/null || cp -a "$2"/{bin,lib} "$d/toolchain/"; install -m755 "$ici/burst" "$d/bin/burst"; install -m755 "$ici/relay-rustc" "$d/relay/rustc"; }
prend() { ln -sfn "$1" "$P/.c" && mv -fT "$P/.c" "$P/current"; }
pose 1 "$A"; sleep 1.1; pose 2 "$B"; prend 1; ln -s "$P/current/burst/bin/burst" "$HOME/.local/bin/burst"; VA=$("$A/bin/rustc" -V); VB=$("$B/bin/rustc" -V); echo "$VA | $VB"
printf '[build]\nrustc-wrapper = "%s"\n' "$S" > "$HOME/.cargo/config.toml"
mkdir -p "$O/p"/{dep,app}/src; printf '[workspace]\nmembers = ["app"]\nresolver = "3"\n' > "$O/p/Cargo.toml"; printf '[package]\nname = "app"\nversion = "0.1.0"\nedition = "2024"\n[dependencies]\ndep = { path = "../../d/dep" }\n' > "$O/p/app/Cargo.toml"
mkdir -p "$O/d"; mv "$O/p/dep" "$O/d/dep"; printf '[package]\nname = "dep"\nversion = "0.1.0"\nedition = "2024"\n[workspace]\n' > "$O/d/dep/Cargo.toml"; echo 'pub fn f<T: std::fmt::Debug>(t: T) -> String { format!("{t:?}") }' > "$O/d/dep/src/lib.rs"; echo 'fn main() { println!("{}", dep::f((1u8, "a"))) }' > "$O/p/app/src/main.rs"
bati() { # <dossier cible> <version attendue> <ce qu'on dit>
  r=$(cd "$O/p" && CARGO_INCREMENTAL=0 CARGO_TARGET_DIR=$O/$1 cargo run -q 2>"$O/err"); [ "$r" = '(1, "a")' ] || { cat "$O/err"; dit 1 "$3 : $r"; return; }; dit 0 "$3"
  n=$(find "$O/$1" -name 'libdep*.rlib' -printf '%T@ %p\n' | sort -rn | head -1 | cut -d' ' -f2-); v=$(strings -a "${n:-/dev/null}" | grep -oE "rustc 1\.[0-9.]+[^ ]* \([0-9a-f]{9} [0-9-]+\)" | sort -u | tr '\n' ';'); [ "$v" = "$2;" ]; dit $? "  la dépendance vient bien de $2 ($v)"; }
succes() { "$S" --show-stats | awk '/^Cache hits  /{print $3; exit}'; }
burst > "$O/s" ; grep -q "is off" "$O/s"; dit $? "avant : $(cat "$O/s")"; burst on > "$O/s" 2>&1; dit $? "burst on : $(tail -1 "$O/s")"; [ "$(rustc -V)" = "$VA" ]; dit $? "rustc est le premier"; case "$(readlink "$HOME/.local/bin/cargo")" in "$P/current/"*) true;; *) false;; esac; dit $? "les liens suivent la version active"
for m in 1 0; do export CARGO_MAGASIN=$m; echo "-- magasin $m"; prend 1; "$S" --zero-stats > /dev/null 2>&1; bati a$m "$VA" "premier build"; h=$(succes); bati b$m "$VA" "autre dossier"; echo "      sccache : ${h:-0} puis $(succes) repris"
  prend 2; [ "$(rustc -V)" = "$VB" ]; dit $? "mis à jour sans rien refaire"; bati b$m "$VB" "même dossier après la mise à jour"; bati c$m "$VB" "dossier neuf après la mise à jour"; prend 1; bati c$m "$VA" "retour en arrière"; bati d$m "$VA" "dossier neuf après le retour"; prend 2; bati e$m "$VB" "remis à jour"; done
echo 'x' > "$HOME/.local/bin/cargo.bak"; burst off > "$O/s"; dit $? "burst off : $(cat "$O/s")"; [ "$(ls "$HOME/.local/bin" | tr '\n' ' ')" = "burst cargo.bak " ]; dit $? "plus un lien : $(ls "$HOME/.local/bin" | tr '\n' ' ')"
echo moi > "$HOME/.local/bin/cargo"; burst on > "$O/s" 2>&1; [ $? = 1 ] && [ "$(cat "$HOME/.local/bin/cargo")" = moi ] && [ ! -e "$HOME/.local/bin/rustc" ]; dit $? "un cargo à lui n'est pas écrasé : $(tail -1 "$O/s")"; rm "$HOME/.local/bin/cargo"
burst on > /dev/null 2>&1; rm -rf "$P"; rm "$HOME/.local/bin/burst"; c=$(env cargo -V 2>&1); [ -n "$c" ] && ! echo "$c" | grep -qi "no such"; dit $? "burst supprimé sans être coupé, on retrouve celui du système : $c"
[ $mal = 0 ] && echo "TOUT EST BON"; exit $mal
