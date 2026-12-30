"""fonctions.py <début> <fin> [n] : fonctions du fil principal entre deux instants de la frise"""
import re,collections,sys
a,b=float(sys.argv[1]),float(sys.argv[2]); L=[]
for l in open("/tmp/froid.txt",errors="replace"):
    m=re.match(r"\s*(\d+)\s+([\d.]+):\s+[0-9a-f]+\s+(.*)",l)
    if m: L.append((m[1],float(m[2]),m[3]))
main=collections.Counter(x[0] for x in L).most_common(1)[0][0]; t0=min(x[1] for x in L if x[0]==main)
W=collections.Counter(re.sub(r"rustc_","",s) for i,t,s in L if i==main and a<=t-t0<b); n=sum(W.values())
for s,c in W.most_common(int(sys.argv[3]) if len(sys.argv)>3 else 14): print(f"{100*c/n:5.1f} {s[:190]}")
