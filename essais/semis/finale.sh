#!/bin/bash
# finale.sh <chaîne> : la vérification finale. D'abord la suite de Cargo et les essais courts ensemble, puis les mesures seules, puis les suites de rustc.
cd ~/.cache/rustc-rapide-inc || exit 1; c=$1; rm -f logs/finale-$c.*
T=8 ./suite-cargo.sh $c & essai/semis/tout.sh $c & python3 essai/semis/racine.py $c > logs/racine-$c.log 2>&1 & wait; echo essais >> logs/finale-$c.etapes
{ python3 essai/semis/mesure.py $c hub build -v semis,froid -n 1; python3 essai/semis/mesure.py $c hub check -v semis,froid -n 1; python3 essai/semis/mesure.py $c hub test -v semis,froid -n 1; } > logs/finale-$c.hub 2>&1; echo hub >> logs/finale-$c.etapes
{ python3 essai/semis/reel.py $c hub build; python3 essai/semis/reel.py $c hub test; } > logs/finale-$c.reel 2>&1; echo reel >> logs/finale-$c.etapes
python3 essai/semis/mesure.py $c natif build -v semis,froid -n 1 > logs/finale-$c.natif 2>&1; python3 essai/semis/reel.py $c natif build >> logs/finale-$c.reel 2>&1; echo natif >> logs/finale-$c.etapes
nice -n 39 ./x.sh unit-$c test compiler/rustc_codegen_ssa compiler/rustc_span compiler/rustc_session compiler/rustc_interface compiler/rustc_metadata compiler/rustc_incremental --stage 1 -j 8 --no-fail-fast > logs/unit-$c.suivi 2>&1; echo unit >> logs/finale-$c.etapes
nice -n 39 ./x.sh ui-$c test tests/ui tests/incremental tests/codegen-units tests/mir-opt --stage 1 -j 10 --no-fail-fast > logs/ui-$c.suivi 2>&1; echo FIN >> logs/finale-$c.etapes
