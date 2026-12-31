#!/bin/bash
# mesure-fleet.sh <chaînes...> : minc2 (constante, ligne, appel, rien), une chaîne après l'autre, sans attendre le calme : lire les instructions
cd ~/.cache/rustc-rapide; for c in "$@"; do nice -n 39 python3 minc2.py $c build -n 1 const ligne appel rien froid; done
