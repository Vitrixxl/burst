#!/bin/bash
# applique.sh : remet l'arbre de construction sur `tout`, plus les modifications pas encore commitées de patch et patch-inc
cd ~/.cache/rustc-rapide/src; for w in patch patch-inc; do git -C $w add -N compiler src library 2>/dev/null; done
cd rustc-1.100.1-src; git diff --name-only --diff-filter=A HEAD | xargs -r rm -f; git reset -q --hard; for w in patch-inc patch; do git -C ../$w diff --binary | git apply --index --whitespace=nowarn || { echo "$w ne s'applique pas"; exit 1; }; done; git diff --cached --stat | tail -1
