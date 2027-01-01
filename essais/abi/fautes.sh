#!/bin/bash
# fautes.sh <chaîne avec fautes.py> [graine] [fautes…] : chaque faute, et quels essais la voient, sans torture puis avec. « - » : rien vu. La faute 0 ne doit être vue par personne.
# J=6 tâches à la fois. Une faute vue s'arrête au premier essai qui échoue dans sa case.
cd ~/.cache/rustc-rapide/essai/abi; t=$1 g=${2:-5000}; shift 2; n=$(wc -l < ~/.cache/rustc-rapide/code-dev/fautes.txt); export TMPDIR=/tmp/fautes-$t; rm -rf $TMPDIR; mkdir -p $TMPDIR; export t g; X=froid=40,ordre=30,regs=20,poison=50,haut=50,pilep=60,graine=7; export X
for i in ${*:-$(seq 0 $((n-1)))}; do for e in motifs motifs128 enveloppes calculs blocs; do for s in "" $X peu=1,graine=3; do echo "$i $e $s"; done; done; done | xargs -d '\n' -P${J:-6} -I{} bash -c 'set -- {}; i=$1 e=$2 s=$3; G=$((g+i*7)); case $e in motifs) c="motifs.py $t -n 4 -j 1 -g $G -f 100 --court";; motifs128) c="motifs.py $t -n 3 -j 1 -g $G -f 80 --court --128";; enveloppes) c="enveloppes.py $t -n 3 -j 1 -g $G -f 50";; calculs) c="calculs.py $t --direct -n 5 -j 1 -g $G";; blocs) c="blocs.py -n 4 -g $((G%1000)) -f 40 -j 1 $t";; esac
r=$(CD_FAUTE=$i CD_TORTURE=$s timeout 600 python3 $c 2>&1); m=seul; [ -n "$s" ] && m=torture; [ "${s:0:3}" = peu ] && m=un_registre; b=$(tail -2 <<< "$r"); if grep -qE "^llvm : |PROGRAMME|officiel refuse|Traceback|sans rapport" <<< "$r" || ! grep -qE "en échec|avec un écart" <<< "$b"; then echo "$i $e $m INVALIDE"; elif grep -qE "[ ,]0 en échec|: 0 programmes avec un écart" <<< "$b"; then echo "$i $e $m -"; else echo "$i $e $m VUE"; fi' > /tmp/fautes-$t.txt
sort -n /tmp/fautes-$t.txt | python3 -c "
import sys,collections
N=open('$HOME/.cache/rustc-rapide/code-dev/fautes.txt').read().split('\n'); D=collections.defaultdict(dict)
for l in sys.stdin: i,e,m,v=l.split(); D[int(i)][e,m]=v
E='motifs motifs128 enveloppes calculs blocs'.split(); M='seul torture un_registre'.split(); print(f\"{'':4}{'':55}\"+' '.join(f'{e:>10}' for e in E)); mal=0
for i in sorted(D): v='VUE' in D[i].values(); nul='INVALIDE' in D[i].values(); mal+=nul or v!=(i>0); print(f'{i:3} {N[i][:54]:55}'+' '.join(f\"{''.join({'VUE':'x','-':'·'}.get(D[i].get((e,m)),'!') for m in M):>10}\" for e in E)+('' if v==(i>0) else '   <<< PAS VUE' if i else '   <<< LA CHAÎNE EST FAUSSE'))
print('x : vue ; ! : essai invalide, à réparer ; dans l\'ordre : seule, avec la torture, avec un seul registre.', mal, 'à revoir')"; rm -rf $TMPDIR
