#!/bin/bash
# reconstruit.sh <nom> [machine] : construit tc/<nom> avec l'état courant (même pas commité) de src/patch-uni, ici ou sur une autre machine. S'arrête si l'état ne peut pas être pris.
R=~/.cache/rustc-rapide; cd $R/src/patch-uni; git add -A || exit 1; if git diff --cached --quiet; then c=$(git rev-parse HEAD); else c=$(git stash create) && [ -n "$c" ] || { echo "ÉTAT PAS PRIS"; exit 1; }; fi; git reset -q
echo "état $c : $(git diff HEAD $c --shortstat) de plus que $(git log --oneline -1)"
if [ -z "$2" ]; then cd ../rustc-1.100.1-src; git checkout -q --detach -f $c || exit 1; cd $R; J=${J:-16} ./construit.sh $1; exit; fi
git push -q --force ssh://$2$R/src/rustc-1.100.1-src $c:refs/heads/recu-$1 || exit 1
ssh $2 "bash -c 'cd $R/src/rustc-1.100.1-src && git checkout -q -f --detach recu-$1 -- && [ \$(git rev-parse HEAD) = $c ] && cd $R && nice -n 39 ./construit.sh $1'"
