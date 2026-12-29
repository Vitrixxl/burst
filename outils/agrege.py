import json,glob,collections,sys
d=sys.argv[1] if len(sys.argv)>1 else "prof"
T=collections.Counter(); N=collections.Counter(); C=collections.Counter()
for f in glob.glob(d+"/*.json"):
    j=json.load(open(f)); s=0
    for q in j["query_data"]:
        t=q["self_time"]; t=t["secs"]+t["nanos"]/1e9; T[q["label"]]+=t; N[q["label"]]+=q["invocation_count"]; s+=t
    C[f.split("/")[-1].rsplit("-",1)[0]]+=s
tot=sum(T.values()); print(f"total {tot:.1f} s de temps propre")
for k,v in T.most_common(60): print(f"{v:7.2f} s {100*v/tot:5.1f} %  {N[k]:10d}  {k}")
print("crates :", ", ".join(f"{k} {v:.1f}" for k,v in C.most_common(40)))
