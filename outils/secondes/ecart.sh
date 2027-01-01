#!/bin/bash
# ecart.sh <chaîne> : une graine avec pannes simulées et une sans, en gardant les listes, puis ce qui diffère vraiment
cd ~/.cache/rustc-rapide/tranches; c=$1; rm -rf target/positions-$c-*; PANNE=.01,.03 python3 positions.py $c 81 0 1 | cut -c1-200; python3 positions.py $c 33 7 2 | grep ÉCART | cut -c1-200
python3 - <<'P'
import glob,collections,os,re
for a in sorted(glob.glob("target/positions-*/avec-*.txt")):
    b=a.replace("avec-","sans-"); L=[[l for l in open(f).read().split("\n") if "DW_AT_" in l] for f in (a,b)]; A,B=map(collections.Counter,L); d=A-B; e=B-A
    print(a[17:],len(L[0]),len(L[1]),"| en plus avec",sum(d.values()),"| en plus sans",sum(e.values()),"| jamais vus de l'autre côté :",len(set(A)-set(B)),len(set(B)-set(A)))
    for n,s in(("avec",set(A)-set(B)),("sans",set(B)-set(A))): [print("   ",n,x[:170]) for x in sorted(s)[:7]]
    k=collections.Counter(re.search(r"DW_AT_\w+",x)[0] for x in d.elements()); print("    sortes :",dict(k))
P
