"""listes.py <journaux> <cible> <ids.tsv> <dossier de sortie> [clés en plus…] : une liste par crate du registre, d'après un build complet noté par RUSTC_BODIES_LOG.
Journal : K empreinte clé gardée : une fonction ; S empreinte symbole : son code ; T symbole : un `static` ; C empreinte : une constante l'a exécutée ; E a b empreinte : le code de a demande b ;
G 0|1 cfg, I clés 0|1 cfg (seulement dans ces corps), V variable[=valeur], O contrôles cible : ce qui doit être pareil pour que la liste serve. Rien n'est perdu : une clé absente de la liste est lue en entier."""
import collections,glob,hashlib,os,shutil,subprocess,sys
from concurrent.futures import ThreadPoolExecutor
J,t,ids,o=sys.argv[1:5]; AUSSI=sys.argv[5:]; K=collections.defaultdict(set); Q=collections.defaultdict(set); E=collections.defaultdict(list); H={}; ici=collections.defaultdict(set); C=set(); A=set(); T=set(); local=set(); reg={}
ID=dict(l.rstrip("\n").split("\t",1) for l in open(ids)) if os.path.exists(ids) else {}
for f in glob.glob(J+"/*.txt")+glob.glob(J+"-local/*.txt"):
    loc="-local/" in f; L=[l.rstrip("\n") for l in open(f)]; P=[l.split() for l in L]; k={p[1] for p in P if p[0]=="K"}
    if not loc: reg[f]=(sorted({p[2] for p in P if p[0]=="K"}),[l for l in L if l[:2] in("G ","I ","V ","O ")])
    for p in P:
        if p[0]=="K":
            K[p[1]].add(p[2]); Q[p[2]].add(p[1])
            if p[3]=="1": A.add(p[1])
        elif p[0]=="S":
            H[p[2]]=p[1]
            if p[1] in k: ici[p[1]].add(p[2])
            if loc: local.add(p[2])
        elif p[0]=="T": T.add(p[1])
        elif p[0]=="C": C.add(p[1])
        elif p[0]=="E":
            E[p[1]].append(p[2]); H.setdefault(p[2],p[3])
            if loc: local.add(p[2])
B=[f for d in("debug","release") for f in glob.glob(f"{t}/{d}/build/*/*/out/*") if os.path.isfile(f) and os.access(f,os.X_OK) and not f.endswith((".rlib",".rmeta",".d",".o"))]
def nm(f): return [l.split()[-1] for l in subprocess.run(["nm","--defined-only",f],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True).stdout.splitlines()]
veut=C|A; cles=set(); fini=set()
with ThreadPoolExecutor(5) as e:
    for L in e.map(nm,B): fini.update(s for s in L if s in H)
# On suit aussi les fonctions des programmes : le code mort en mentionne d'autres, dont rustc vérifie les constantes
vus=fini|local; veut|={H[s] for s in vus if s in H}; pile=list(vus|T); a_voir=set(veut)
# CHANGE=debug_assertions : prévoir un build où ces cfg n'ont plus la même valeur. Une crate qui en regarde un hors d'un corps sera lue en entier : tout ce qu'elle a est demandé, et ce qu'elle cite aussi
pleines=set(); X=set(os.environ.get("CHANGE","").split())
for f,(k,c) in reg.items():
    if any(l[:2]=="G " and l.split(" ",2)[2].split("=")[0] in X for l in c):
        pleines.add(f); a_voir|={h for x in k for h in Q[x]}; pile+=[s for x in k for h in Q[x] for s in ici.get(h,())]; vus|=set(pile)
sup=o+".sup"
if os.path.exists(sup): a_voir|=set(open(sup).read().split())
while a_voir or pile:
    while a_voir:
        h=a_voir.pop(); veut.add(h)
        # Les fonctions d'une même répétition de macro ont la même clé : garder l'une garde les autres
        for k in K.get(h,()):
            if k not in cles: cles.add(k); a_voir|=Q[k]-veut
        pile+=[s for s in ici.get(h,()) if s not in vus]
    while pile:
        for u in E.get(pile.pop(),()):
            if u not in vus:
                vus.add(u); pile.append(u)
                if u in H and H[u] not in veut: a_voir.add(H[u])
open(o+".cles","w").write("\n".join(sorted(cles))+"\n")
for x in AUSSI: cles|=set(open(x).read().split())
shutil.rmtree(o,True); os.makedirs(o); n=m=0; faits=collections.defaultdict(list)
for f,(k,c) in reg.items():
    i=ID.get(f.rsplit("-",1)[1][:-4])
    if not i or f in pleines: continue
    out=[]
    for l in c:
        a,b=l.split(" ",1)
        # OUT_DIR change de place ; c'est à Cargo de savoir si ce que le script y a mis est pareil
        if a=="G": out.append("cfg "+b)
        elif a=="I": out.append("in "+b)
        elif a=="V" and not b.startswith("OUT_DIR"): out.append("env "+b)
        elif a=="O": x,y=b.split(" ",1); out+=["checks "+x,"target "+y]
    h=hashlib.sha1(i.encode()).hexdigest(); j=len(faits[h]); faits[h].append(1); n+=len(k); m+=sum(x in cles for x in k)
    open(f"{o}/{h}.{j}","w").write("\n".join(out+[("asked " if x in cles else "known ")+x for x in k])+"\n")
print(len(pleines),"crates lues en entier :"," ".join(sorted(f.split("/")[-1].rsplit("-",1)[0] for f in pleines))[:500]) if X else None
print(f"{len(B)} programmes ; {len(faits)} crates du registre, {n} corps, demandés {m} ({100*m/max(1,n):.0f} %)")
