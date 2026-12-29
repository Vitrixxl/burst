#!/bin/sh
# pousse.sh : envoie la branche rapide à workstation2 et y met l'arbre de construction à jour
cd ~/.cache/rustc-rapide/src/patch && git push -qf workstation2:.cache/rustc-rapide/src/rustc-1.100.1-src rapide:recu && ssh workstation2 'cd ~/.cache/rustc-rapide/src/rustc-1.100.1-src; and git reset -q --hard recu; and git log --oneline | head -1'
