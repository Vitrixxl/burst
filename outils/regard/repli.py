"""repli.py <temps.html> <chaque.tsv> : ce que coûte un corps manquant : refaire la crate et tout ce qui en dépend. Projection, en secondes, sur 5 et 20 cœurs ; à part, ce que coûterait la crate seule."""
import sys; A=sys.argv; s=open("projette.py").read().split("fin=max(")[0]; exec(s)
TOUT=dict(X); AV={i:list(av[i]) for i in av}; suiv=collections.defaultdict(set)
for i in AV:
    for j,k in AV[i]: suiv[j].add(i)
LOC=set(os.environ.get("LOCALES","").split(","))
def dep(i):
    v={i}; p=[i]
    while p:
        for j in suiv[p.pop()]:
            if j not in v: v.add(j); p.append(j)
    return v
def essai(S):
    global X,av
    X={i:TOUT[i] for i in S}; av=collections.defaultdict(list,{i:[(j,k) for j,k in AV.get(i,[]) if j in S] for i in S}); return joue(5)[0],joue(20)[0],sum(sum(TOUT[i]) for i in S)
n=lambda *a: [i for i in TOUT if I[i]["name"] in a and "build" not in I[i]["target"] and "run" not in I[i]["target"]]
REG={i for i in TOUT if I[i]["name"] not in LOC}
print("tout le build : 5 cœurs %.1f s, 20 cœurs %.1f s, CPU %.0f s"%essai(set(TOUT)))
for l in A[3:]:
    S=set(); [S.update(dep(i)) for i in n(*l.split(","))]
    if not S: print(l,"absente"); continue
    a,b,c=essai(S); d=essai(S&REG); L=essai(set(n(*l.split(",")))); print(f"{l:28} {len(S):4} crates à refaire : 5 cœurs {a:5.1f} s, 20 cœurs {b:5.1f} s, CPU {c:4.0f} s ; sans les crates du projet {len(S&REG)} : {d[0]:.1f} / {d[1]:.1f} s ; elle seule {L[0]:.1f} / {L[1]:.1f} s")
