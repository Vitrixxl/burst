#!/bin/bash
# reunit.sh [construit <nom> <fils>] : rebase coupure, incremental et final sur rapide, refait tout, et y met l'arbre de construction de cette machine
set -e; cd ~/.cache/rustc-rapide/src; G="git -c user.name=banc -c user.email=banc@localhost"; o=$(git -C patch-tout merge-base coupure rapide 2>/dev/null); anc=${ANCIEN:-$(git -C patch rev-parse ORIG_BASE 2>/dev/null || git -C patch-svh merge-base HEAD rapide)}
for w in patch-svh patch-inc patch-final; do (cd $w; [ -z "$(git status --porcelain)" ] || { echo "$w : modifications en attente"; exit 1; }; $G rebase -q --onto rapide $anc); done
git -C patch tag -f ORIG_BASE rapide > /dev/null
cd patch-tout; $G reset -q --hard coupure; $G cherry-pick rapide..incremental rapide..final > /dev/null; echo "tout : $(git log --oneline rapide..tout | wc -l) commits sur rapide $(git rev-parse --short rapide)"; git log --oneline rapide..tout | sort -k2 | uniq -d -f1
cd ../rustc-1.100.1-src; git checkout -q --detach tout; git log --oneline -1
