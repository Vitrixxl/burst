"""graphe.py : le vrai graphe des unités (cargo --unit-graph) posé sur un build mesuré (--timings), qui, lui, ne dit que la dernière dépendance attendue."""
import collections,json,re
def nom(p):
    m=re.search(r"#(?:(.+)@)?([^@#]+)$",p); return m[1] or p.split("#")[0].rstrip("/").split("/")[-1],m[2]
def aretes(ug,U):
    G=json.load(open(ug))["units"]; K=collections.defaultdict(list)
    def sorte(t):
        t=t.strip(); return "run" if "(run)" in t else "script" if "build" in t and "script" in t else "bin:"+t.split()[0] if t.endswith('"bin"') else "lib"
    for u in U: K[(u["version"],sorte(u["target"]),tuple(sorted(u.get("features") or [])),u["name"])].append(u["i"])
    m={}; rate=0
    paq={}
    for x in G: paq.setdefault(x["pkg_id"],None)
    for a,x in enumerate(G):
        n,v=nom(x["pkg_id"]); k=x["target"]["kind"][0]; s="run" if x["mode"]=="run-custom-build" else "script" if k=="custom-build" else "bin:"+x["target"]["name"] if k=="bin" else "lib"
        c=[q for q in K if q[0]==v and q[1]==s and q[2]==tuple(sorted(x["features"])) and q[3] in(n,x["target"]["name"],x["target"]["name"].replace("_","-")) and K[q]]
        if not c: rate+=1; print("sans mesure :",n,v,s,x["mode"]); continue
        m[a]=K[c[0]].pop(0)
    av=collections.defaultdict(list)
    for a,x in enumerate(G):
        if a not in m: continue
        k=x["target"]["kind"][0]; objets=k in("bin","proc-macro","custom-build","cdylib","dylib","staticlib") and x["mode"]!="run-custom-build"
        for d in x["dependencies"]:
            y=G[d["index"]]
            if d["index"] in m: av[m[a]].append((m[d["index"]],0 if not objets and x["mode"]=="build" and y["mode"]=="build" and y["target"]["kind"][0] in("lib","rlib") else 1))
    return av,m,rate
