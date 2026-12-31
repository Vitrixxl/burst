"""projette.py <temps.html> <chaque.tsv> [cœurs…] : rejoue un build mesuré avec un autre nombre de cœurs. Chaque rustc = un frontal sur un fil, puis le reste de son CPU, réparti sur 16 unités au plus. Vérifié d'abord avec le nombre de cœurs de la mesure."""
import collections,heapq,json,os,re,sys
ZSTD,ZMAX,RING=[float(x) for x in os.environ.get("C","40,8,8").split(",")]
U=json.loads(re.search(r"const UNIT_DATA = (\[.*?\]);\n",open(sys.argv[1]).read(),re.S)[1]); I={u["i"]:u for u in U}; C=collections.defaultdict(list); CPU_C={"zstd-sys":(ZSTD,ZMAX),"ring":(RING,1.5)}
for l in open(sys.argv[2]):
    n,t,r,g,s,m=l.rstrip("\n").split("\t"); C[n].append(float(s))
av=collections.defaultdict(list); X={}
# --timings ne dit que la dernière dépendance attendue : sans GRAPHE (cargo --unit-graph), la projection est trop belle
if os.environ.get("GRAPHE"):
    sys.path.insert(0,os.path.expanduser("~/.cache/rustc-rapide/regard")); import graphe; av,_,_=graphe.aretes(os.environ["GRAPHE"],U)
else:
  for u in U:
    for k in u.get("unblocked_units",[]): av[k].append((u["i"],1))
    for k in u.get("unblocked_rmeta_units",[]): av[k].append((u["i"],0))
for u in sorted(U,key=lambda u:-u["duration"]):
    f=next((s[1]["end"] for s in (u.get("sections") or []) if s[0]=="frontend"),u["duration"]); l=C.get((u["target"].split()[0] if u["target"].strip().endswith('"bin"') else u["name"]).replace("-","_"),[]); run="run" in u["target"] or u.get("mode")=="run-custom-build"; cpu=u["duration"]
    if not run and l: cpu=l.pop(l.index(max(l,key=lambda c:-abs(c-u["duration"]) if len(l)>1 else 0)))
    # un programme n'annonce pas la fin de son frontal : FB dit quelle part de son CPU il prend
    if not run and u["target"].strip().endswith('"bin"'): f=cpu*float(os.environ.get("FB","0.3"))
    X[u["i"]]=(min(f,cpu),max(0,cpu-f))
    # un script qui compile du C le fait en parallèle : CPU_C dit combien il a vraiment coûté, et son plus long fichier
    if run and u["duration"]>2: a,b=CPU_C.get(u["name"],(u["duration"],1)); X[u["i"]]=(b,max(0,a-b))
def joue(N,sans_attente=False):
    suiv=collections.defaultdict(list); reste={}
    for i in X: reste[i]=len(av[i]); [suiv[(j,k)].append(i) for j,k in av[i]]
    # priorité : la plus longue chaîne derrière
    L={}
    def ch(i):
        if i not in L: L[i]=0; L[i]=sum(X[i])/1+max([ch(j) for k in(0,1) for j in suiv[(i,k)]] or [0])
        return L[i]
    sys.setrecursionlimit(9999); [ch(i) for i in X]
    pret=[(-L[i],i) for i in X if reste[i]==0]; heapq.heapify(pret); cours={}; t=0; occ=0
    def libere(i,k):
        for j in suiv[(i,k)]:
            reste[j]-=1
            if reste[j]==0: heapq.heappush(pret,(-L[j],j))
    while pret or cours:
        while pret and len(cours)<N: _,i=heapq.heappop(pret); cours[i]=[0,X[i][0]]
        # chacun un cœur ; ceux qui génèrent du code se partagent les cœurs libres
        gen=[i for i in cours if cours[i][0]==1]; libre=N-len(cours); part={i:1 for i in cours}
        for i in gen: part[i]=min(16,1+libre/len(gen))
        d=min(cours[i][1]/part[i] for i in cours); t+=d; occ+=d*sum(part.values())
        for i in list(cours):
            cours[i][1]-=d*part[i]
            if cours[i][1]<=1e-9:
                if cours[i][0]==0: libere(i,0); cours[i]=[1,X[i][1]]
                if cours[i][0]==1 and cours[i][1]<=1e-9: libere(i,1); del cours[i]
    return t,occ/t/N
fin=max(u["start"]+u["duration"] for u in U); print(f"{sys.argv[1]} : mesuré {fin:.1f} s ; CPU {sum(sum(x) for x in X.values()):.0f} s ; "+" ; ".join(f"{N} cœurs {joue(int(N))[0]:.1f} s ({100*joue(int(N))[1]:.0f} % occupés)" for N in (sys.argv[3:] or ["5","12","20","1000"])))
