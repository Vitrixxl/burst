#!/bin/bash
# essais.sh <passages> <projet:sorte,…> <chaîne[@VAR=valeur]…> : plusieurs chaînes ou réglages à tour de rôle, builds neufs sans profil, machine réservée
d=~/.cache/rustc-rapide; autres() { for t in $d/taches/*/; do n=$(basename $t); case $n in neuf-*) continue;; esac; [ -f $t/sid ] && [ ! -f $t/code ] && kill -0 $(cat $t/sid) 2>/dev/null && return 0; done; return 1; }
k=0; while [ $k -lt 3 ]; do if autres || { [ -n "$(find $d/RESERVEE -mmin -60 2>/dev/null)" ] && ! grep -q "agent tranches" $d/RESERVEE; }; then k=0; else k=$((k+1)); fi; sleep 2; done
grep -qs "agent tranches" $d/RESERVEE || echo "agent tranches : builds à froid, ${MIN:-10} min à partir de $(date +%H:%M)" > $d/RESERVEE; date; cd $d/neuf; n=$1 Q=${2//,/ }; shift 2
for i in $(seq $n); do for q in $Q; do for c; do e=; [[ $c = *@* ]] && e=${c#*@}; for essai in 1 2 3 4 5; do CALME=900 AUTRES=.17 PROFIL=0 ENVS="$e" $d/jeu.sh garde python3 neuf.py ${c%%@*} ${q%:*} ${q#*:} es-${c//[@=]/-}-${q%:*}-${q#*:}-$i > s-essai; r=$?; [ $r = 4 ] && { echo "la machine n'est jamais au calme, arrêt à $c $q $i"; grep -q "agent tranches" $d/RESERVEE && rm $d/RESERVEE; exit 4; }; [ $r = 3 ] || [ $r = 75 ] || break; [ $r = 75 ] && { echo "le jeu a repris, refait"; continue; }; echo "refait : $(cut -c1-60 s-essai) $(grep -o "autres.*" s-essai)"; done; [ $r = 0 ] || echo "À ÉCARTER ($r) $c $q $i"; done; done; done
[ -n "$GARDE" ] || { grep -qs "agent tranches" $d/RESERVEE && rm $d/RESERVEE; }; date
python3 - $n "$Q" "$@" <<'P'
import json, re, sys
n, Q, *C = sys.argv[1:]
for q in Q.split():
    p, s = q.split(":")
    for c in C:
        X = [json.load(open(f"res/es-{re.sub('[@=]', '-', c)}-{p}-{s}-{i}.json")) for i in range(1, int(n) + 1)]; t = [x["fin"] - x["debut"] for x in X]
        print(f"{p:6} {s:6} {c:34} {' '.join('%.2f' % v for v in t)} s, milieu {sorted(t)[len(t) // 2]:.2f}  CPU {sorted(x['coeurs'][-1][1] - x['coeurs'][0][1] for x in X)[len(X) // 2]:.0f} s  {sum(r['g'] for r in X[0]['rustc']):.0f} G  RAM du plus gros {max(max(r['ram'] for r in x['rustc']) for x in X)} Mo ; pointe de tout le build {' '.join(str(x.get('pointe', 0)) for x in X)} Mo")
P
