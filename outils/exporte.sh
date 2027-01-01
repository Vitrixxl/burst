#!/bin/bash
# exporte.sh : réécrit patches/ depuis les branches git, reprend les scripts de travail, et refuse tout nom privé.
# local.sed (remplacements) et local.interdit (motifs refusés) sont propres à la machine : ils ne sont pas publiés.
set -euo pipefail
ici=$(cd "$(dirname "$0")/.." && pwd); W=${RAPIDE:-$HOME/.cache/rustc-rapide}; cd "$W/src/patch"
[ -s "$ici/local.interdit" ] || { echo "local.interdit manque : rien n'est exporté"; exit 1; }
o=$(git rev-list --max-parents=0 rapide); rm -rf "$ici"/patches/*; mkdir -p "$ici/patches/rapide"
f() { git format-patch -q --no-signature --zero-commit -N -o "$ici/patches/$1" "$2..$1"; }
f rapide "$o"; : > "$ici/patches/departs"
# La version réunie, en un seul correctif sur les sources officielles : c'est elle qui fait foi. Les séries montrent les étapes.
git diff --binary "$o" uni > "$ici/patches/uni.patch"
# La prochaine version, tant qu'elle n'a pas remplacé la précédente
[ -n "${SUITE:-}" ] && git diff --binary "$o" "$SUITE" > "$ici/patches/suite.patch" || true
for s in incremental coupure final tout relier; do git rev-parse -q --verify $s >/dev/null || continue
  b=$(git merge-base rapide $s); [ "$b" = "$(git rev-parse $s)" ] && continue; mkdir -p "$ici/patches/$s"; f $s "$b"; echo "$s $(git rev-list --count "$o..$b")" >> "$ici/patches/departs"; done
# Les scripts de travail, sans les noms privés
for x in ensemble.py suite-liens.sh tache.sh cibles.sh reunit.sh mesure-fleet.sh agrege.py alterne.sh bench.py compte.c configs-ws2.py critique.py faux.sh enrobe.py fige.sh final.sh inc.py juste.sh minc2.py pareil.py pointe.py pousse.sh profinc.sh quicpu.py reg.sh suite.sh tableau.py x.sh reconstruit.sh suites.sh martele.sh guette.sh abandons.sh frise.py fonctions.py perf-fleet.sh perf-froid.sh prof.sh lignes-froid.py charge.py reel.py seul.py bascule.sh; do [ -f "$W/$x" ] && cp "$W/$x" "$ici/outils/"; done
c() { [ -d "$W/$1" ] && rsync -a --exclude target --exclude '*.log' --exclude __pycache__ --exclude 'rustc-ice-*' "$W/$1/" "$ici/$2/" || true; }
for x in verifie-u.sh essais-u.sh construit.sh applique.sh phases.sh lit-froid.py trace-rouge.sh diffrm.py cycle.py froid.py dort.py defauts.py ui-final.sh lit-uif.py complet.sh cargo-reprise.sh profligne.sh calme.sh chaine.sh ddmin.py diag2.py essais.sh iface.py installe.sh officiels.sh pousse-svh.sh reduit.py suis.sh; do [ -f "$W/$x" ] && cp "$W/$x" "$ici/outils/coupure/"; done
c bolt outils/bolt; c outils-inc outils/incremental; c final outils/pgo; c alloc outils/alloc; c essai/juste essais/juste; c essai/faux essais/faux; c essai/coupure essais/coupure; c essai/corpus essais/corpus; c essai/blocages essais/blocages; c essai/worktrees essais/worktrees; c essai/raccord essais/raccord; c essai/lignes essais/lignes; c essai/fils essais/fils; c essai/relier essais/relier; c essai/positions essais/positions; c essai/magasin essais/magasin; c essai/semis essais/semis; c essai/abi essais/abi; c essai/installe essais/installe; c essai/suite essais/suite; c essai/fraicheur essais/fraicheur; mkdir -p "$ici/essais/bibliotheques"; for x in biblio/biblio.sh crates/crates.py; do [ -f "$W/essai/$x" ] && cp "$W/essai/$x" "$ici/essais/bibliotheques/"; done; for x in memoire.sh outils-reels.py jetons.py rejeu.py; do [ -f "$W/essai/$x" ] && cp "$W/essai/$x" "$ici/essais/"; done
for n in pgo incremental coupure; do [ -f "$W/reprise/$n.md" ] && cp "$W/reprise/$n.md" "$ici/docs/"; done
cd "$ici"
# L'adresse de la machine n'a rien à faire dans la signature
find patches outils -name '*.patch' -exec sed -i -E 's/^From: .*<[^>]*>$/From: rustc-rapide <rustc-rapide@localhost>/' {} +
# Un fichier disparu ferait échouer grep, donc passer le contrôle : seulement ceux qui existent, et tout autre code que « rien trouvé » est un refus
L=$(git ls-files -co --exclude-standard | while read -r x; do if [ -f "$x" ]; then echo "$x"; fi; done); [ -f local.sed ] && sed -i -f local.sed $(grep -lIE . $L)
r=0; grep -nIiE -f local.interdit $L || r=$?
[ $r = 1 ] || { echo "REFUSÉ : ces lignes ne doivent pas être publiées (ou le contrôle a échoué, code $r)"; exit 1; }
echo "propre : $(wc -l <<< "$L") fichiers, $(du -ch $L | tail -1 | cut -f1)"; cat patches/departs
