import re,collections,sys
R=[l.rstrip("\n") for l in open(sys.argv[1],errors="replace") if l.startswith("ROUGE")]; C=collections.Counter(); V=collections.defaultdict(set)
for l in R:
    a,b=l[6:].split(" <- ",1); k=re.match(r"\w+",a)[0]; m=re.match(r"\w+",b)[0]; C[(k,m)]+=1; V[(k,m)].add((a,b))
print(len(R),"nœuds refaits"); g=lambda s:re.sub(r"\b\w+\[\w{4}\]::","",s)
for (k,m),n in C.most_common(int(sys.argv[2]) if len(sys.argv)>2 else 40):
    x=sorted(V[(k,m)])[len(V[(k,m)])//2]; print(n,k,"<-",m,"|",g(x[0])[:110],"|",g(x[1])[:100])
print("-- collecte"); [print(g(l)[:400]) for l in R if re.match(r"ROUGE (collect_and|codegen_unit|is_codegened)",l)][:8]
