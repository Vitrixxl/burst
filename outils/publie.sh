#!/bin/bash
# publie.sh <message> : exporte, contrôle, commite et pousse. Si le contrôle refuse, rien n'est commité ni poussé.
set -euo pipefail
cd "$(dirname "$0")/.."; bash outils/exporte.sh; git add -A
# Le contrôle porte une seconde fois sur ce qui va vraiment être commité
r=0; git grep --cached -nIiE -f local.interdit -- . || r=$?; [ $r = 1 ] || { git reset -q; echo "REFUSÉ, rien n'est commité"; exit 1; }
git commit -qm "$1

Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>"; git push -q; git log --oneline -1
