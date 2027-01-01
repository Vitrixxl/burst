#!/bin/bash
# installe.sh <dossier des archives d'essai> : l'installateur dans des systèmes neufs, trois à la fois
# QUOI="ubuntu:24.04 rustup,debian:trixie sans" pour n'en jouer que quelques-uns
export D=$(dirname "$(realpath "$0")"); I=$HOME/dev/rustc-rapide/install.sh; A=$(realpath "$1"); O=$(mktemp -d -p ~/.cache/rustc-rapide/install)
un() { rdock run --rm --network host -v $2:/arch:ro -v $3:/install.sh:ro -v ~/.cache/rustc-rapide/install/rustup-init:/rustup-init:ro -v ~/.cache/rustc-rapide/tc/1.100.1:/officiel:ro -v $D/dedans.sh:/dedans.sh:ro $1 sh /dedans.sh $4; }; export -f un
tr , '\n' <<< "${QUOI:-ubuntu:24.04 sans,ubuntu:24.04 rustup,debian:trixie sans,fedora:latest rustup,archlinux:base rustup,debian:bookworm refus,alpine:3.23 refus}" | nice -n 39 xargs -P 3 -I{} bash -c 'set -- {}; n=${1//[:\/]/-}-$2; timeout 900 bash -c "un $1 '$A' '$I' $2" > '$O'/$n 2>&1; echo "code $?" >> '$O'/$n'
for f in $O/*; do echo "== ${f##*/}"; grep -vE '^(ok|$)' $f; echo "   $(grep -c ^ok $f) bons, $(grep -c RATÉ $f) ratés"; done; echo $O
