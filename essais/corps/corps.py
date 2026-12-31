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
    shutil.rmtree(W); os.makedirs(W+"/j"); os.makedirs(W+"/j2"); s,ref=r(W+"/ref",None,True,opt); assert s=="ok",ref; K={}; cond=[]
    for l in open(glob.glob(W+"/j/dep-*")[0]):
        p=l.split()
        if p[0]=="K": K.setdefault(p[2],[]).append(p[1])
        elif p[0]=="G": cond.append("cfg "+l[2:].strip())
        elif p[0]=="I": cond.append("in "+l[2:].strip())
        elif p[0]=="O": a,b=l[2:].strip().split(" ",1); cond+=["checks "+a,"target "+b]
    k=sorted(K); ecrit=lambda f,g,c=None: open(f,"w").write("\n".join((cond if c is None else c)+[("asked " if x in g else "known ")+x for x in k])+"\n"); ecrit(W+"/tout",set(k)); s,o=r(W+"/tout.d",W+"/tout",opt=opt); assert (s,o)==("ok",ref),(s,o)
    def un(i):
        ecrit(f"{W}/l{i}",set(k)-{k[i]}); x=r(f"{W}/d{i}",f"{W}/l{i}",opt=opt); shutil.rmtree(f"{W}/d{i}",True); return x
    with ThreadPoolExecutor(4) as e: R=list(e.map(un,range(len(k))))
    C={"arrêt dans dep":0,"arrêt dans prog":0,"même programme":0}
    for i,(s,o) in enumerate(R):
        if s=="ok" and o==ref: C["même programme"]+=1
        elif s in("dep","prog") and "missing body" in o and "panicked" not in o: C["arrêt dans "+s]+=1
        else: faux+=1; print("FAUX",opt,s,K[k[i]],"\n".join(o.splitlines()[:6])[:700])
    # Un par un, on enlève tout ce qui peut l'être : la plus petite liste donne encore le même programme
    g=[x for i,x in enumerate(k) if R[i][0]!="ok"]; ecrit(W+"/min",set(g)); s,o=r(W+"/min.d",W+"/min",opt=opt); print(opt or "sans optimisation",len(k),"corps ;",C,"; liste minimale",len(g),":",("même programme" if (s,o)==("ok",ref) else s+" "+o[:300]))
    # Une liste dont les conditions ne tiennent plus, abîmée ou incomplète ne change rien : tout est lu
    ch=lambda n,g: [g if c.startswith(n) else c for c in cond]; X=[("cfg qui n'est plus mis",[*cond,"cfg 1 inconnu"],0),("cfg mis depuis",[*cond,"cfg 0 unix"],0),("variable différente",[*cond,"env PAS_LA=1"],0),("autre cible",ch("target","target autre"),0),("contrôles en plus",ch("checks","checks 0"),1)]
    def tout_lu(nom,texte):
        global faux
        if texte is None: os.path.exists(W+"/x") and os.remove(W+"/x")
        else: open(W+"/x","w").write(texte)
        bon=r(W+"/x.d",W+"/x",opt=opt)==("ok",ref); faux+=not bon; return f"{nom} {'ok' if bon else 'FAUX'}"
    vide="".join(f"known {x}\n" for x in k); assert r(W+"/x.d",(open(W+"/x","w").write("\n".join(cond)+"\n"+vide),W+"/x")[1],opt=opt)[0]!="ok"
    print("  tout est lu :",", ".join([tout_lu(n,"\n".join(c)+"\n"+vide) for n,c,dev in X if not(dev and opt)]+[tout_lu("liste abîmée",vide+"known zz\n"),tout_lu("liste absente",None),tout_lu("clés inconnues","\n".join(cond)+"\n")]))
shutil.rmtree(W,True); print("0 faux" if not faux else f"{faux} FAUX"); sys.exit(bool(faux))
