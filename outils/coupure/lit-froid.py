"""lit-froid.py <début> <fin> [n] : fonctions qui prennent le temps du fil principal entre deux instants (perf-froid.sh)"""
import re,collections,sys
L=[]
for l in open("/tmp/froid.txt",errors="replace"):
    m=re.match(r"\s*(\d+)\s+([\d.]+):\s+[0-9a-f]+\s+(.*)",l)
    if m: L.append((m[1],float(m[2]),m[3]))
tid=collections.Counter(x[0] for x in L).most_common(1)[0][0]; S=[(t,s) for i,t,s in L if i==tid]; t0=S[0][0]; a,b=float(sys.argv[1]),float(sys.argv[2])
W=collections.Counter(re.sub(r"rustc_","",s) for t,s in S if a<=t-t0<=b); n=sum(W.values()); G=collections.Counter()
for s,c in W.items():
    m=re.search(r"([a-z_]\w+(?:::\w+)?)",s); G[m[1] if m else s]+=c
print(len(S),n,round(S[-1][0]-t0,1)); print(" ; ".join(f"{100*c/n:.1f} {g}" for g,c in G.most_common(24)))
for s,c in W.most_common(int(sys.argv[3]) if len(sys.argv)>3 else 45): print(f"{100*c/n:5.2f} {s[:175]}")
