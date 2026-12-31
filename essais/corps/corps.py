"""corps.py <chaîne> : retire chaque corps un à un. Admis : une erreur « missing body », ou un programme qui fait exactement la même chose. Jamais autre chose."""
import glob,os,shutil,subprocess,sys,re
from concurrent.futures import ThreadPoolExecutor
T=os.path.abspath(sys.argv[1]); I=os.path.dirname(os.path.abspath(__file__)); W="/dev/shm/regard-c"; shutil.rmtree(W,True); os.makedirs(W+"/j"); os.makedirs(W+"/j2")
def r(d,liste=None,journal=False,opt=()):
    os.makedirs(d,exist_ok=True); e={**os.environ,"RUSTC_JOBS_FRONTEND":"1"}; x=dict(e)
    if liste: x["RUSTC_BODIES"]=liste
    if journal: x["RUSTC_BODIES_LOG"]=W+"/j"; e["RUSTC_BODIES_LOG"]=W+"/j2"
    if liste: e["RUSTC_BODIES_IN_USE"]="1"
    a=subprocess.run([T+"/bin/rustc","--edition=2021","--crate-type=rlib","--crate-name=dep","--emit=metadata,link","--cap-lints=allow","-o",d+"/libdep.rlib",*opt,I+"/dep.rs"],env=x,capture_output=True,text=True)
    if a.returncode: return "dep",a.stderr
    a=subprocess.run([T+"/bin/rustc","--edition=2021","--crate-name=prog","--extern","dep="+d+"/libdep.rlib","-o",d+"/prog",*opt,I+"/prog.rs"],env=e,capture_output=True,text=True)
    if a.returncode: return "prog",a.stderr
    try: p=subprocess.run([d+"/prog"],capture_output=True,text=True,timeout=10)
    except subprocess.TimeoutExpired: return "BOUCLE",""
    return "ok",f"{p.returncode}\n{p.stdout}\n{p.stderr}"
faux=0
for opt in ((),("-Copt-level=2",)):
    shutil.rmtree(W); os.makedirs(W+"/j"); os.makedirs(W+"/j2"); s,ref=r(W+"/ref",None,True,opt); assert s=="ok",ref; K={}; 
    for l in open(glob.glob(W+"/j/dep-*")[0]):
        p=l.split()
        if p[0]=="K": K.setdefault(p[2],[]).append(p[1])
    k=sorted(K); open(W+"/tout","w").write("\n".join(k)); s,o=r(W+"/tout.d",W+"/tout",opt=opt); assert (s,o)==("ok",ref),(s,o)
    def un(i):
        open(f"{W}/l{i}","w").write("\n".join(k[:i]+k[i+1:])); x=r(f"{W}/d{i}",f"{W}/l{i}",opt=opt); shutil.rmtree(f"{W}/d{i}",True); return x
    with ThreadPoolExecutor(4) as e: R=list(e.map(un,range(len(k))))
    C={"arrêt dans dep":0,"arrêt dans prog":0,"même programme":0}
    for i,(s,o) in enumerate(R):
        if s=="ok" and o==ref: C["même programme"]+=1
        elif s in("dep","prog") and "missing body" in o and "panicked" not in o: C["arrêt dans "+s]+=1
        else: faux+=1; print("FAUX",opt,s,K[k[i]],"\n".join(o.splitlines()[:6])[:700])
    # Un par un, on enlève tout ce qui peut l'être : la plus petite liste donne encore le même programme
    g=[x for i,x in enumerate(k) if R[i][0]!="ok"]; open(W+"/min","w").write("\n".join(g)); s,o=r(W+"/min.d",W+"/min",opt=opt); print(opt or "sans optimisation",len(k),"corps ;",C,"; liste minimale",len(g),":",("même programme" if (s,o)==("ok",ref) else s+" "+o[:300]))
shutil.rmtree(W,True); print("0 faux" if not faux else f"{faux} FAUX"); sys.exit(bool(faux))
