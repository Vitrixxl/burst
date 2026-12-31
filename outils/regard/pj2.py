import sys; sys.argv=[sys.argv[0]]+sys.argv[1:]; s=open("projette.py").read().split("fin=max(")[0]; exec(s)
# plus long chemin avec des cœurs à volonté : frontal, puis CPU/16
D={i:(X[i][0],X[i][1]/16) for i in X}; F={}; P={}
def fin(i):
    if i in F: return F[i]
    b=0; q=None
    for j,k in av[i]:
        e=fin(j)[0 if k==0 else 1]
        if e>b: b=e; q=j
    F[i]=(b+D[i][0],b+sum(D[i])); P[i]=q; return F[i]
sys.setrecursionlimit(9999); i=max(X,key=lambda i:fin(i)[1]); print(f"{fin(i)[1]:.1f} s :"); L=[]
while i is not None: L.append(f"{I[i]['name']}{I[i]['target'][:12]} frontal {D[i][0]:.1f} + code {D[i][1]:.1f} (CPU {X[i][1]:.0f})"); i=P[i]
print("  <  ".join(L[:9]))
