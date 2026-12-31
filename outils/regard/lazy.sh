#!/bin/bash
# lazy.sh rustc args… : enveloppe de Cargo. LISTE = corps demandés, JOURNAL = dossier où noter, CONF = vérifications sautées ; seulement les crates du registre
case " $* " in *" --cap-lints "*) [ -n "$JOURNAL" ] && export RUSTC_BODIES_LOG=$JOURNAL; [ -n "$LISTE" ] && export RUSTC_BODIES=$LISTE; [ -n "$CONF" ] && export RUSTC_TRUST=$CONF;; *" --crate-name ___ "*) ;; *) [ -n "$JOURNAL" ] && export RUSTC_BODIES_LOG=$JOURNAL-local;; esac
[ -n "$LISTE" ] && export RUSTC_BODIES_IN_USE=1; [ -n "$NOTE" ] && { n=? t=? s=? h=hote; for a in "$@"; do case "$p" in --crate-name) n=$a;; --crate-type) t=$a;; esac; p=$a; done; c=local; case " $* " in *" --cap-lints "*) c=reg;; esac; case " $* " in *" -C debuginfo=2 "*) h=cible;; esac; [ "$n" = ? ] || printf '%s\t%s\t%s\t%s\t%s\t%s\n' $$ "$n" "$t" "$c" "$h" "$s" >> "$NOTE"; }
exec "$@"
