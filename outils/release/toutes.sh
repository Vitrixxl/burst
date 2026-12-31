#!/bin/bash
# enveloppe de rustc : un dossier de cache pour chaque crate, comme si elle faisait partie de l'espace de travail
r=$1; shift; case " $* " in *" -C opt-level=3 "*|*" -Copt-level=3 "*) export RUSTC_MODULE_CACHE=/tmp/toutes-$PPID/$$;; esac
$r "$@"; c=$?; rm -rf "$RUSTC_MODULE_CACHE"; exit $c
