#!/bin/bash
# lazy.sh rustc args… : enveloppe de Cargo. JOURNAL et IDS = où noter ; LISTES = dossier des listes de listes.py. rustc vérifie lui-même que la liste vaut encore. Réglages dans lazy.conf, hors de l'environnement : le magasin en met une partie dans ses clés
[ -f ~/.cache/rustc-rapide/regard/lazy.conf ] && . ~/.cache/rustc-rapide/regard/lazy.conf
C=; [ -n "$CHAQUE" ] && C=$HOME/.cache/rustc-rapide/regard/chaque
[ -z "$JOURNAL$LISTES" ] && exec $C "$@"
n=? s=? r=0; f=(); for a in "$@"; do case "$p" in --crate-name) n=$a;; --cfg) f+=("$a");; esac; case "$a" in *.rs) s=$a;; esac; p=$a; done; case " $* " in *" --cap-lints "*) r=1;; esac
if [ "$n" != ? ] && [ "$n" != ___ ]; then
  # L'identité : la crate, ses sources, et ce que Cargo et son script lui ont mis comme cfg
  id="$n|$s|$(printf '%s\n' "${f[@]}" | sort | tr '\n' ',')"
  if [ -n "$JOURNAL" ]; then [ -n "$IDS" ] && printf '%s\t%s\n' $$ "$id" >> "$IDS"; [ $r = 1 ] && export RUSTC_BODIES_LOG=$JOURNAL || export RUSTC_BODIES_LOG=$JOURNAL-local
  elif [ $r = 1 ]; then h=$(printf '%s' "$id" | sha1sum | cut -d' ' -f1); [ -f "$LISTES/$h.0" ] && export RUSTC_BODIES=$LISTES/$h.0; fi
fi
[ -n "$LISTES" ] && export RUSTC_BODIES_IN_USE=1
exec $C "$@"
