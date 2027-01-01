#!/bin/bash
# tache.sh : lancer un calcul long sur n'importe quelle machine, et être prévenu à la seconde où il finit, sans jamais regarder s'il est fini.
#   tache.sh machines                          charge, mémoire libre et tâches en cours de chaque machine
#   tache.sh lance <machine|libre> <nom> <<'E' le script bash à lancer est lu sur l'entrée ; rend la main tout de suite
#   tache.sh attend <nom> [lignes]             se termine quand la tâche finit, avec son code et la fin de sa sortie : à lancer EN ARRIÈRE-PLAN
#   tache.sh voit <nom> [lignes]               où elle en est, sans attendre
#   tache.sh arrete <nom>                      l'arrête, avec tout ce qu'elle a lancé et rien d'autre
# Machine réservée pour des mesures : fichier ~/.cache/rustc-rapide/RESERVEE (qui, jusqu'à quand), valable une heure ; RESERVE=1 pour y lancer les siennes.
# VITE=1 tache.sh lance … : passe devant les autres sans attendre son tour ; réservé au chantier principal, pour la version à installer.
# Sur ows, la tâche se fige toute seule pendant que l'utilisateur joue, et repart après une minute de calme.
# Sur une machine pleine (charge au-dessus de 1,25 fois ses fils), la tâche attend son tour. Les noms sont uniques. Priorité la plus basse partout. Ailleurs que sur ows, le script part de ~/.cache/rustc-rapide.
M="ows workstation workstation2 archlinux"; I=$HOME/.cache/rustc-rapide/taches; mkdir -p $I
sur() { local m=$1; shift; if [ $m = ows ]; then bash -s "$@"; else ssh -o ConnectTimeout=6 $m bash -s "$@"; fi; }
etat() { sur $1 <<'E'
m=$(awk '/MemAvailable/{print int($2/1048576)}' /proc/meminfo); n=$(nproc); c=$(cut -d' ' -f1 /proc/loadavg); t=
for d in ~/.cache/rustc-rapide/taches/*/; do [ -f $d/sid ] && [ ! -f $d/code ] && kill -0 $(cat $d/sid) 2>/dev/null && t="$t $(basename $d)"; done; [ -n "$(find ~/.cache/rustc-rapide/RESERVEE -mmin -60 2>/dev/null)" ] && { m=0; t="$t (RÉSERVÉE : $(head -1 ~/.cache/rustc-rapide/RESERVEE))"; }; echo "$c $n $m$t"
E
}
ou() { cat $I/$1.machine 2>/dev/null || { echo "tâche inconnue : $1" >&2; exit 1; }; }
case "${1:-}" in
machines) for m in $M; do ( e=$(etat $m 2>/dev/null); set -- $e; [ -n "$1" ] && printf '%-13s charge %5s sur %2s fils, %2s Go libres ; tâches :%s\n' $m $1 $2 $3 "$(shift 3; echo " $*")" || echo "$m : injoignable" ) & done; wait;;
lance) m=$2 n=$3; [[ $n =~ ^[a-zA-Z0-9._-]+$ ]] || { echo "nom : lettres, chiffres, . _ -"; exit 1; }; s=$(cat)
  if [ "$m" = libre ]; then m=$(for x in $M; do ( e=$(etat $x 2>/dev/null); set -- $e; [ "${3:-0}" -ge 5 ] && awk -v m=$x -v c=$1 -v n=$2 'BEGIN {print c/n, m}' ) & done | sort -n | head -1 | cut -d' ' -f2); [ -n "$m" ] || { echo "aucune machine n'a 5 Go libres"; exit 1; }; fi
  { echo "n=$n; RESERVE=${RESERVE:-}; VITE=${VITE:-}"; echo "cat > /tmp/tache-$n.sh <<'FIN_DU_SCRIPT'"; echo "$s"; echo "FIN_DU_SCRIPT"; cat <<'E'
r=~/.cache/rustc-rapide/RESERVEE; [ -n "$(find $r -mmin -60 2>/dev/null)" ] && [ -z "$RESERVE" ] && { echo "RESERVEE $(head -1 $r)"; exit; }
d=~/.cache/rustc-rapide/taches/$n; [ -f $d/sid ] && [ ! -f $d/code ] && kill -0 $(cat $d/sid) 2>/dev/null && { echo "DEJA"; exit; }
# MAX_OWS : deux tâches vives au plus sur le PC de l'utilisateur, sauf VITE
if [ "$(uname -n)" = ows ] && [ -z "$VITE" ]; then v=0; for t in ~/.cache/rustc-rapide/taches/*/; do [ -f $t/sid ] && [ ! -f $t/code ] && kill -0 $(cat $t/sid) 2>/dev/null && ! ps -o stat= -s $(cat $t/sid) 2>/dev/null | grep -q T && v=$((v+1)); done; ch=$(cat /sys/class/thermal/thermal_zone*/temp 2>/dev/null | sort -rn | head -1); [ $v -ge 2 ] || [ ${ch:-0} -ge 92000 ] && { echo "RESERVEE ows a déjà $v tâches ou est trop chaude (${ch%000} °C) : prends une autre machine ou réessaie plus tard"; exit; }; fi
rm -rf $d; mkdir -p $d; mv /tmp/tache-$n.sh $d/script; cd ~/.cache/rustc-rapide; p=19; [ "$(nice)" -lt 0 ] && p=39; [ -n "$VITE" ] && p=$((p-8))
# Sur ows, un groupe à elle : sinon un redémarrage de T3 Code la tue avec lui
g=; [ "$(uname -n)" = ows ] && systemd-run --user --scope -q true 2>/dev/null && g="systemd-run --user --scope -q --collect"
setsid nohup $g bash -c 'echo $$ > $0/sid; n=$(nproc); i=0; [ $1 = 11 ] || [ $1 = 31 ] && i=240; while [ $(cut -d. -f1 /proc/loadavg) -ge $((n*5/4)) ] && [ $i -lt 240 ]; do echo "en attente : machine pleine" > $0/sortie; sleep $((5+RANDOM%6)); i=$((i+1)); done; g=; [ $(uname -n) = ows ] && g="$HOME/.cache/rustc-rapide/jeu.sh fige"; nice -n $1 ionice -c3 $g bash $0/script > $0/sortie 2>&1; echo $? > $0/code.neuf; mv $0/code.neuf $0/code' $d $p > /dev/null 2>&1 < /dev/null &
E
  } | sur $m > /tmp/tache-reponse-$n; r=$(cat /tmp/tache-reponse-$n); rm -f /tmp/tache-reponse-$n; case "$r" in DEJA*) echo "$n tourne déjà sur $m"; exit 1;; RESERVEE*) echo "$m est réservée : ${r#RESERVEE }"; exit 1;; esac; echo $m > $I/$n.machine; echo "$n lancée sur $m ; suite : tache.sh attend $n, en arrière-plan";;
attend) m=$(ou $2) || exit 1; for essai in 1 2 3 4 5; do sur $m $2 ${3:-25} <<'E'
d=~/.cache/rustc-rapide/taches/$1; while [ ! -f $d/code ]; do [ -f $d/sid ] && ! kill -0 $(cat $d/sid) 2>/dev/null && sleep 2 && [ ! -f $d/code ] && { echo "$1 : arrêtée ou tuée"; tail -n $2 $d/sortie; exit 9; }; sleep 1; done
echo "$1 : code $(cat $d/code)"; tail -n $2 $d/sortie; exit 0
E
  r=$?; [ $r = 255 ] || exit $r; sleep 5; done; echo "liaison perdue avec $m"; exit 255;;
voit) m=$(ou $2) || exit 1; sur $m $2 ${3:-15} <<'E'
d=~/.cache/rustc-rapide/taches/$1; [ -f $d/code ] && echo "finie, code $(cat $d/code)" || echo "en cours"; tail -n $2 $d/sortie
E
;;
arrete) m=$(ou $2) || exit 1; sur $m $2 <<'E'
d=~/.cache/rustc-rapide/taches/$1; s=$(cat $d/sid); pkill -TERM -s $s; sleep 2; pkill -KILL -s $s; echo "$1 arrêtée"
E
;;
*) sed -n 2,9p "$0";;
esac
