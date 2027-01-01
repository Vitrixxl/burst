#!/bin/sh
# dedans.sh <sans|rustup|refus> : ce que vit quelqu'un qui installe burst sur un système neuf. Lancé dans le conteneur.
set -u; mal=0; N=$(ls /arch | sed -n "s/burst-v\([0-9.]*\)-.*zst$/\1/p"); export HOME=/root PATH="/root/.local/bin:$PATH" BURST_VERSION=v$N BURST_FROM=file:///arch CARGO_TERM_COLOR=never
dit() { if [ "$1" = 0 ]; then echo "ok    $2"; else echo "RATÉ  $2"; mal=1; fi; }
if [ "$1" = refus ]; then sh /install.sh > /tmp/s 2>&1; c=$?; [ $c = 1 ] && [ ! -e /root/.local/share/burst ]; dit $? "refusé sans rien laisser : $(cat /tmp/s)"; exit $mal; fi
q="curl gcc zstd tar"; if command -v apt-get > /dev/null; then apt-get -qq update && apt-get -qq install -y curl gcc zstd libc6-dev > /dev/null; elif command -v dnf > /dev/null; then dnf -qy install $q > /dev/null; else pacman -Sy --noconfirm --needed $q > /dev/null; fi 2> /dev/null
V="rustc 1.100.1 ($(zstd -dcq /arch/*.zst 2>/dev/null | tar -xOf - burst/VERSION | sed "s/.*(\([0-9a-f]*\) .*/\1/")"; avant=
if [ "$1" = rustup ]; then /rustup-init -y --no-modify-path --default-toolchain none > /dev/null 2>&1; . /root/.cargo/env; rustup -q toolchain link officiel /officiel; rustup -q default officiel 2> /dev/null; avant=$(rustc -V); echo "      avant : $avant"; fi
essaie() { rm -rf /tmp/p; mkdir -p /tmp/p; cd /tmp/p; cargo new -q --vcs none e && cd e && cargo run -q && cargo run -q --release && cargo test -q > /dev/null 2>&1 && cargo doc -q; }
sh /install.sh > /tmp/s 2>&1; dit $? "installé : $(tail -1 /tmp/s)"; case "$(cd /; rustc -V)" in "$V"*) true;; *) false;; esac; dit $? "rustc est celui de burst : $(rustc -V)"
[ "$(essaie 2>&1 | grep -c 'Hello, world!')" = 2 ]; dit $? "un projet neuf : build, --release, test, doc"
sh /install.sh > /tmp/s 2>&1; dit $? "relancé : $(head -1 /tmp/s)"
if [ "$1" = rustup ]; then [ "$(cargo +officiel -V)" != "$(cargo -V)" ] || [ "$(rustc +officiel -V)" = "$avant" ]; dit $? "+officiel reste l'ancien : $(rustc +officiel -V)"
  mkdir -p /tmp/q; cd /tmp/q; printf '[toolchain]\nchannel = "officiel"\n' > rust-toolchain.toml; [ "$(rustc -V)" = "$avant" ]; dit $? "rust-toolchain.toml est respecté"; cd /; fi
burst off > /tmp/s 2>&1; dit $? "burst off : $(cat /tmp/s)"; a=$(cd /; rustc -V 2> /dev/null); [ "$a" = "$avant" ]; dit $? "on retrouve ce qu'on avait : ${a:-rien}"
burst on > /tmp/s 2>&1; dit $? "burst on : $(tail -1 /tmp/s)"
# une nouvelle version, sous un autre numéro : même archive
mkdir -p /v98; ln -s /arch/burst-v$N-x86_64-linux-gnu.tar.zst /v98/burst-v98-x86_64-linux-gnu.tar.zst; sed "s/v$N/v98/" /arch/*.sha256 > /v98/burst-v98-x86_64-linux-gnu.tar.zst.sha256
BURST_VERSION=v98 BURST_FROM=file:///v98 sh /install.sh > /tmp/s 2>&1; dit $? "mise à jour : $(tail -1 /tmp/s)"; [ "$(readlink /root/.local/share/burst/current)" = 98 ] && [ "$(essaie 2>&1 | grep -c 'Hello, world!')" = 2 ]; dit $? "le projet compile après la mise à jour"
mkdir /v99; printf 'abc  x\n' > /v99/burst-v99-x86_64-linux-gnu.tar.zst.sha256; cp /arch/*.sha256 /v99/burst-v99-x86_64-linux-gnu.tar.zst; BURST_VERSION=v99 BURST_FROM=file:///v99 sh /install.sh > /tmp/s 2>&1; [ $? = 1 ] && [ "$(readlink /root/.local/share/burst/current)" = 98 ]; dit $? "archive abîmée refusée : $(tail -1 /tmp/s | cut -c1-60)…"; [ "$(ls -A /root/.local/share/burst | tr '\n' ' ')" = "$N 98 current " ]; dit $? "pas de reste : $(ls -A /root/.local/share/burst | tr '\n' ' ')"
cd /; burst uninstall > /tmp/s 2>&1; dit $? "retiré : $(head -1 /tmp/s | cut -c1-40)"; a=$(rustc -V 2> /dev/null); [ "$a" = "$avant" ] && [ ! -e /root/.local/share/burst ] && [ -z "$(ls -A /root/.local/bin 2> /dev/null)" ]; dit $? "plus rien à lui : $(ls -A /root/.local/bin | tr '\n' ' ')"
[ $mal = 0 ] && echo "TOUT EST BON"; exit $mal
