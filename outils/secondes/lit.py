"""lit.py <évènements.tsv> [min ms] : ce qu'un rustc a fait, fil par fil : les activités génériques les plus à l'extérieur"""
import collections,sys
m=float(sys.argv[2])*1000 if len(sys.argv)>2 else 60000; by=collections.defaultdict(list)
for l in open(sys.argv[1]):
    p,t,a,b,k,n,x=l.rstrip("\n").split("\t"); by[p].append((int(a),int(b),t,k,n,x))
Z=min(e[0] for E in by.values() for e in E)
for p,E in sorted(by.items(),key=lambda q:min(e[0] for e in q[1])):
    z=min(e[0] for e in E); f=max(e[1] for e in E); ppal=[e for e in E if e[4] in("codegen_crate","resolve_crate","expand_crate","analysis")]; M=ppal[0][2] if ppal else None
    print(f"== {p} de {(z-Z)/1e6:.2f} à {(f-Z)/1e6:.2f} : {(f-z)/1e6:.2f} s"); T=collections.defaultdict(list)
    for e in E:
        if e[3]=="GenericActivity" or e[2]==M: T[e[2]].append(e)
    out=[]
    for t,S in T.items():
        fin=0
        for e in sorted(S,key=lambda e:(e[0],-e[1])):
            if e[0]>=fin and e[4]!="LLVM_passes": fin=e[1]; out.append(e)
    for a,b,t,k,n,x in sorted(out):
        if b-a>=m: print(f"  {(a-z)/1e6:7.3f} -> {(b-z)/1e6:7.3f} {(b-a)/1e6:6.3f} {'principal' if t==M else 'fil '+t:>9} {n} {x[-46:]}")
