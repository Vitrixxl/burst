"""compteur.py <journal>... : raccourcis comparés au calcul complet, et ceux qui n'ont pas pu être pris"""
import sys,collections
for f in sys.argv[1:]:
    C=collections.defaultdict(lambda:[0,0]); P=0
    try: L=open(f,errors="replace").read().splitlines()
    except FileNotFoundError: print(f,": rien"); continue
    for l in L:
        x=l.split("\t")
        if len(x)==3 and x[1].isdigit() and x[2].isdigit(): C[x[0]][0]+=int(x[1]); C[x[0]][1]+=int(x[2])
    print(f"== {f} : {sum(v[0] for v in C.values()):,} comparaisons".replace(","," "))
    for k,(a,b) in sorted(C.items(),key=lambda y:-y[1][0]): print(f"  {k:45} {a:>11} comparés {b:>11} pas pris")
