#!/bin/sh
# envoie la branche incremental sur workstation et y met l'arbre à jour
cd ~/.cache/rustc-rapide/src/patch-inc && git push -q -f workstation:.cache/rustc-rapide-inc/src/rustc-1.100.1-src incremental:refs/heads/recu && ssh workstation 'cd ~/.cache/rustc-rapide-inc/src/rustc-1.100.1-src; and git reset -q --hard recu; and git log --oneline | head -1'
