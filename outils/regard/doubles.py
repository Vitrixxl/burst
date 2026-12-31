"""doubles.py <cible> : fonctions produites en double entre crates, et fonctions de la std qui ne dépendent que de la std"""
import collections,glob,os,re,subprocess,sys
t=sys.argv[1]; L=glob.glob(t+"/debug/build/*/*/out/lib*.rlib")+[f for f in glob.glob(t+"/debug/build/*/*/out/*") if os.access(f,os.X_OK) and os.path.isfile(f) and not f.endswith((".rlib",".rmeta",".d"))]
S=collections.defaultdict(list); n=oct_=0; H=collections.Counter()
for f in [x for x in L if x.endswith(".rlib")]:
    for l in subprocess.run(["nm","-S","--defined-only",f],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True).stdout.splitlines():
        p=l.split()
        if len(p)==4 and p[2] in "tTwW": z=int(p[1],16); S[p[3]].append((os.path.basename(os.path.dirname(os.path.dirname(os.path.dirname(f)))),z)); n+=1; oct_+=z
STD={"core","alloc","std","hashbrown","compiler_builtins"}
RC=re.compile(r"C(?:s[0-9A-Za-z]*_)?(\d+)_?")
def crates(s):
    if not s.startswith("_R"): return {"?"}
    r=set()
    for m in RC.finditer(s):
        n=s[m.end():m.end()+int(m[1])] if int(m[1])<60 else ""
        if len(n)==int(m[1]) and re.fullmatch(r"[a-z_][a-z0-9_]*",n): r.add(n)
    return r
FIN=re.compile(r"C(?:s[0-9A-Za-z]*_)?(\d+)_?([a-z_][a-z0-9_]*)$")
def nu(s):
    # v0 finit par la crate qui a produit l'instance : la même fonction porte un autre nom dans chaque crate
    m=FIN.search(s) if s.startswith("_R") else None
    return s[:m.start()] if m and int(m[1])==len(m[2]) else s
S2=collections.defaultdict(list)
for k,v in S.items(): S2[nu(k)]+=v
S=S2
d=do=sn=so=sd=sdo=0; T=collections.Counter()
for s,v in S.items():
    z=max(x[1] for x in v); k=len(v)-1; d+=k; do+=k*z; c=crates(s)
    if c and c<=STD: sn+=len(v); so+=len(v)*z; sd+=k; sdo+=k*z; T[s]+=len(v)*z
print(f"{len(L)} fichiers ; {n} fonctions, {oct_/1e6:.1f} Mo ; en double {100*d/n:.1f} % des fonctions, {100*do/oct_:.1f} % des octets ; std sur std {100*sn/n:.1f} % des fonctions, {100*so/oct_:.1f} % des octets ({len(T)} différentes)")
c=0; k=0
for s,v in T.most_common(): 
    c+=v; k+=1
    if k in(500,2000,5000): print(f"  les {k} premières couvrent {100*c/oct_:.1f} % des octets")
for s,v in T.most_common(6): print(f"  {len(S[s])}x {v} {s[:140]}")
