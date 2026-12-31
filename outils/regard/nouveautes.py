"""nouveautes.py <chaîne> <projet git> <commits> [sauter] : combien de vrais commits appellent une fonction d'une dépendance que rien ne demandait avant ? Un build partiel devrait alors recompiler cette crate et tout ce qui en dépend.
Les dépendances sont notées une fois, en entier ; à chaque commit, les crates de l'espace de travail le sont de nouveau, sans incrémental."""
import collections,glob,os,re,shutil,subprocess,sys,time
W=os.path.expanduser("~/.cache/rustc-rapide/regard"); c,p,n=sys.argv[1],sys.argv[2],int(sys.argv[3]); saut=int(sys.argv[4]) if len(sys.argv)>4 else 0; S=f"{W}/bench/{p}"; T="/dev/shm/regard-n"; J="/dev/shm/regard-nj"; d=f"{W}/tc/{c}"
git=lambda *a: subprocess.run(["git","-C",S,*a],capture_output=True,text=True).stdout
haut=git("rev-parse","HEAD").strip() if not os.path.exists(W+f"/{p}.tete") else open(W+f"/{p}.tete").read().strip(); open(W+f"/{p}.tete","w").write(haut)
C=git("log",haut,"--first-parent","--format=%h",f"--skip={saut}","-n",str(n),"--","*.rs").split()[::-1]
for x in(T,J,J+"-local"): shutil.rmtree(x,True)
os.makedirs(J); os.makedirs(J+"-local"); open(W+"/lazy.conf","w").write(f"JOURNAL={J}\n")
e={**os.environ,"RUSTC":d+"/bin/rustc","RUSTC_WRAPPER":W+"/lazy.sh","RUSTFLAGS":"-Clinker-features=-lld","CARGO_MAGASIN":"0","CARGO_SEMIS":"0","CARGO_NET_OFFLINE":"true","CARGO_TERM_COLOR":"never","CARGO_TARGET_DIR":T,"CARGO_INCREMENTAL":"0"}
K=collections.defaultdict(set); Q=collections.defaultdict(set); E=collections.defaultdict(list); H={}; ici=collections.defaultdict(set); base=set(); T0=set(); CR={}
def lit(f,loc):
    s=set(); nom=os.path.basename(f).rsplit("-",1)[0]; P=[l.split() for l in open(f)]; k={q[1] for q in P if q[0]=="K"}
    for q in P:
        if q[0]=="K" and not loc:
            K[q[1]].add(q[2]); Q[q[2]].add(q[1]); CR[q[2]]=nom
            if q[3]=="1": base.add(q[1])
        elif q[0]=="S":
            H[q[2]]=q[1]
            if loc: s.add(q[2])
            elif q[1] in k: ici[q[1]].add(q[2])
        elif q[0]=="T" and not loc: T0.add(q[1])
        elif q[0]=="C": (s if loc else base).add("C"+q[1] if loc else q[1])
        elif q[0]=="E":
            H.setdefault(q[2],q[3])
            if loc: s.add(q[2])
            else: E[q[1]].append(q[2])
    return s
def ferme(locaux):
    veut=set(base)|{x[1:] for x in locaux if x[0]=="C"}; vus={x for x in locaux if x[0]!="C"}|T0; pile=list(vus); a_voir=veut|{H[s] for s in vus if s in H}; veut=set(); cles=set()
    while a_voir or pile:
        while a_voir:
            h=a_voir.pop(); veut.add(h)
            for k in K.get(h,()):
                if k not in cles: cles.add(k); a_voir|=Q[k]-veut
            pile+=[s for s in ici.get(h,()) if s not in vus]
        while pile:
            for u in E.get(pile.pop(),()):
                if u not in vus:
                    vus.add(u); pile.append(u)
                    if u in H and H[u] not in veut: a_voir.add(H[u])
    return cles
L={}; present=None; vus=set(); lock=None; manques=0; faits=0; jours=[]; hist=collections.Counter()
for i,x in enumerate(C):
    subprocess.run(["git","-C",S,"checkout","-q","-f",x],check=True); l=git("rev-parse",f"{x}:Cargo.lock"); a=time.time()
    if os.environ.get("CHERCHE"): subprocess.run([d+"/bin/cargo","fetch"],cwd=S,env={**e,"CARGO_NET_OFFLINE":"false"},capture_output=True); a=time.time()  # dépendances publiques, dans le CARGO_HOME donné
    r=subprocess.run(["nice","-n","19",d+"/bin/cargo","build","--offline","-j","5"],cwd=S,env=e,capture_output=True,text=True,errors="replace")
    if r.returncode: print(x,"ne se construit pas :",next((y for y in r.stderr.splitlines() if y.startswith("error")),"")[:140],flush=True); continue
    for f in glob.glob(J+"/*.txt"):
        if f not in vus: vus.add(f); lit(f,False); os.remove(f)
    neufs=0
    for f in sorted(glob.glob(J+"-local/*.txt"),key=os.path.getmtime): L[os.path.basename(f).rsplit("-",1)[0]]=lit(f,True); os.remove(f); neufs+=1
    k=ferme(set().union(*L.values())) & set(CR); faits+=1
    if present is None or l!=lock: note="départ" if present is None else "Cargo.lock changé : de toute façon une autre compilation"; present=(present or set())|k
    else:
        m=k-present; cr=collections.Counter(CR[y] for y in m); note=f"{len(m)} fonctions neuves : "+", ".join(f"{a} {b}" for a,b in cr.most_common(6)) if m else "rien de neuf"
        if m: manques+=1; hist.update(cr.keys()); present|={y for y in CR if CR[y] in cr}|m  # la crate est alors compilée en entier
    lock=l; print(f"{i+1:3} {x} {time.time()-a:5.0f} s, {neufs:2} crates notées, demandées {100*len(k)/len(CR):.0f} % ; {note}",flush=True)
os.remove(W+"/lazy.conf"); subprocess.run(["git","-C",S,"checkout","-q","-f",haut]); [shutil.rmtree(x,True) for x in(T,J,J+"-local")]
assert faits>1,"aucun commit construit : rien n'est prouvé"
print(f"{p} : {faits} commits, {manques} appellent une fonction que rien ne demandait ({100*manques/max(1,faits-1):.0f} %) ; crates en cause : {dict(hist.most_common(12))}")
