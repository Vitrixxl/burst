exec(open("modele.py").read().split("\nr={}\n")[0])
import collections
# Builds dont on voit toute la sortie : ni tail, ni head, ni grep, ni -q
D=collections.defaultdict(list); caches=collections.Counter()
for a in U:
    for p,d,s in a["fin2"]:
        c=cat(a,p,s); coupe=bool(re.search(r"\b(tail|head|grep|rg|awk|sed)\b|\s-q\b|--quiet|/dev/null",a["i"]))
        if coupe and a["comp"]<20: caches[c]+=s; continue
        D[c].append((len(a["regs"]),a["locs"],s,a["titre"],a["t0"],tuple(a["regs"])))
for c,L in sorted(D.items()):
    T=sum(x[2] for x in L); print(f"\n{c} : {len(L)} builds à sortie entière, {T/3600:.1f} h ; sortie coupée {caches[c]/3600:.1f} h")
    for lo,hi in((0,0),(1,9),(10,49),(50,999)):
        k=[x for x in L if lo<=x[0]<=hi]; print(f"   {lo}-{hi} crates du registre : {len(k)} builds, {sum(x[2] for x in k)/3600:.2f} h ({100*sum(x[2] for x in k)/max(T,1):.0f} %)")
    vus=collections.Counter(); neufs=dej=0
    for n,l,s,t,q,r in sorted(L,key=lambda x:x[4]):
        if n>=10:
            m=sum((c,x) in vus for x in r); 
            if m>=.8*n: dej+=s
            else: neufs+=s
        for x in r: vus[(c,x)]+=1
    print(f"   parmi les builds d'au moins 10 crates : {dej/3600:.2f} h où 80 % des crates avaient déjà été compilées pareil (le magasin sert), {neufs/3600:.2f} h de vraiment nouveau")
