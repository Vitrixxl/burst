"""frise.py [pas en ms] : ce que fait le fil principal au fil du temps, et combien les autres travaillent (après perf-fleet.sh, sur /tmp/froid.txt)"""
import re,collections,sys
P=float(sys.argv[1])/1000 if len(sys.argv)>1 else .1; L=[]
for l in open("/tmp/froid.txt",errors="replace"):
    m=re.match(r"\s*(\d+)\s+([\d.]+):\s+[0-9a-f]+\s+(.*)",l)
    if m: L.append((m[1],float(m[2]),m[3]))
main=collections.Counter(x[0] for x in L).most_common(1)[0][0]; t0=min(x[1] for x in L if x[0]==main); M=collections.defaultdict(collections.Counter); A=collections.Counter(); N=collections.Counter()
for i,t,s in L:
    k=int((t-t0)/P)
    if i==main: N[k]+=1; m=re.search(r"(?:rustc_)?([a-z_]+)::",re.sub(r"^<?[&*]*","",s)); M[k][m[1] if m else "?"]+=1
    else: A[k]+=1
for k in sorted(N): n=N[k]; print(f"{k*P:5.2f} s  principal {n:4d}  autres {A[k]:4d}  "+" ".join(f"{100*v//n}% {c}" for c,v in M[k].most_common(5)))
