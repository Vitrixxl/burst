#!/bin/bash
# pousse-svh.sh : envoie l'état du worktree patch-svh (même non validé) à archlinux et y met l'arbre de construction à jour
set -e; cd ~/.cache/rustc-rapide/src/patch-svh; export GIT_INDEX_FILE=$(mktemp -u); trap 'rm -f $GIT_INDEX_FILE' EXIT
git read-tree HEAD; git add -A; t=$(git write-tree); c=$(git commit-tree $t -p HEAD -m essai)
git push -qf archlinux:.cache/rustc-rapide/src/rustc-1.100.1-src $c:refs/heads/recu
ssh archlinux "cd ~/.cache/rustc-rapide/src/rustc-1.100.1-src; and git checkout -q -f --detach recu; and git log --oneline -1; and git diff --stat HEAD~1 | tail -1"
