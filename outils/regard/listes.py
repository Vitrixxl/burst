"""listes.py <journaux> <cible> <sortie> [check] : la liste des corps demandés, d'après un build complet noté par RUSTC_BODIES_LOG.
K empreinte clé inline_always : une fonction lue ; S empreinte symbole : son code ; T symbole : un `static` ; C empreinte : une constante l'a exécutée ; E a b : le code de a demande b."""
import collections,glob,os,subprocess,sys
from concurrent.futures import ThreadPoolExecutor
J,t,o=sys.argv[1:4]; check=len(sys.argv)>4; K=collections.defaultdict(set); Q=collections.defaultdict(set); E=collections.defaultdict(list); H={}; ici=collections.defaultdict(set); C=set(); A=set(); T=set(); local=set(); reg=set()
for f in glob.glob(J+"/*.txt")+glob.glob(J+"-local/*.txt"):
    L=[l.split() for l in open(f)]; loc="-local/" in f; k={p[1] for p in L if p[0]=="K"}
    for p in L:
        if p[0]=="K":
            K[p[1]].add(p[2]); Q[p[2]].add(p[1])
            if p[3]=="1": A.add(p[1])
            if not loc: reg.add(p[2])
        elif p[0]=="S":
            H[p[2]]=p[1]
            if p[1] in k: ici[p[1]].add(p[2])
            if loc: local.add(p[2])
        elif p[0]=="T": T.add(p[1])
        elif p[0]=="C": C.add(p[1])
        elif p[0]=="E":
            E[p[1]].append(p[2])
            if len(p)>3: H.setdefault(p[2],p[3])
            if loc: local.add(p[2])
B=[f for f in glob.glob(t+"/debug/build/*/*/out/*") if os.path.isfile(f) and os.access(f,os.X_OK) and not f.endswith((".rlib",".rmeta",".d",".o"))]
def nm(f): return [l.split()[-1] for l in subprocess.run(["nm","--defined-only",f],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True).stdout.splitlines()]
veut=set(C)|A; cles=set(); vus=set(); sup=o+".sup"
if os.path.exists(sup): veut|=set(open(sup).read().split())
pile=[]
if not check:
    fini=set()
    with ThreadPoolExecutor(5) as e:
        for L in e.map(nm,B): fini.update(s for s in L if s in H)
    # On suit aussi les fonctions des programmes : le code mort en mentionne d'autres, dont rustc vérifie les constantes
    vus=fini|local; veut|={H[s] for s in vus if s in H}; pile=list(vus|T)
a_voir=set(veut)
while a_voir or pile:
    while a_voir:
        h=a_voir.pop(); veut.add(h)
        # Les fonctions d'une même répétition de macro ont la même clé : garder l'une garde les autres
        for k in K.get(h,()):
            if k not in cles: cles.add(k); a_voir|=Q[k]-veut
        if not check: pile+=[s for s in ici.get(h,()) if s not in vus]
    while pile:
        s=pile.pop()
        for u in E.get(s,()):
            if u not in vus:
                vus.add(u); pile.append(u)
                if u in H and H[u] not in veut: a_voir.add(H[u])
open(o,"w").write("\n".join(sorted(cles))+"\n")
print(f"{len(B)} programmes ; registre : {len(reg)} corps, demandés {len(cles&reg)} ({100*len(cles&reg)/max(1,len(reg)):.0f} %)")
