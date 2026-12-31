"""mes.py <projet> <build|check> <tours> <variante…> : à froid, en alternance ; instructions, mur, CPU, RAM propre de pointe (somme des processus, 50 fois par seconde).
Variante = chaîne[:LISTE[:confiance]] ; LISTE = nom d'une liste ou vide. Cible dans /dev/shm."""
import collections,os,re,resource,shutil,statistics as st,subprocess,sys,threading,time
H=os.path.expanduser("~/.cache/rustc-rapide"); W=H+"/regard"; p,q,n=sys.argv[1],sys.argv[2],int(sys.argv[3]); V=sys.argv[4:]; T="/dev/shm/regard-m"; J=os.environ.get("J","5")
def ram(sid):
    t=0
    for x in os.listdir("/proc"):
        if x.isdigit():
            try:
                if int(open(f"/proc/{x}/stat").read().rsplit(")",1)[1].split()[3])==sid: t+=int(re.search(r"RssAnon:\s+(\d+)",open(f"/proc/{x}/status").read())[1])
            except (OSError,TypeError,ValueError,IndexError): pass
    return t//1024
R=collections.defaultdict(list)
for i in range(n):
    for v in (V if i%2==0 else V[::-1]):
        c,l,t,*_=(v.split(":")+["",""]); d=f"{W}/tc/{c}" if os.path.isdir(f"{W}/tc/{c}") else f"{H}/tc/{c}"; shutil.rmtree(T,True)
        e={k:x for k,x in os.environ.items() if k not in("LISTE","CONF","JOURNAL")}; e.update(RUSTC=d+"/bin/rustc",RUSTC_WRAPPER=W+"/lazy.sh",RUSTFLAGS="-Clinker-features=-lld",CARGO_MAGASIN="0",CARGO_SEMIS="0",CARGO_NET_OFFLINE="true",CARGO_TERM_COLOR="never",CARGO_TARGET_DIR=T)
        if l: e["LISTE"]=f"{W}/{l}"
        if t: e["CONF"]=t
        r0=resource.getrusage(resource.RUSAGE_CHILDREN); a=time.monotonic(); m=[0]; fin=threading.Event()
        P=subprocess.Popen(["nice","-n","19",H+"/compte",d+"/bin/cargo",q,"--offline","-j",J],cwd=f"{W}/bench/{p}",env=e,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,errors="replace",start_new_session=True)
        def s():
            while not fin.wait(0.02): m[0]=max(m[0],ram(P.pid))
        th=threading.Thread(target=s); th.start(); o=P.communicate()[0]; b=time.monotonic()-a; fin.set(); th.join(); r1=resource.getrusage(resource.RUSAGE_CHILDREN)
        if P.returncode: print(v,"ÉCHEC",[x[:200] for x in o.splitlines() if x.startswith("error")][:6]); continue
        g=float(re.search(r"COMPTE ([\d.]+)",o)[1]); cib=int(subprocess.run(["du","-sm",T],stdout=subprocess.PIPE,text=True).stdout.split()[0])
        R[v].append((g,b,r1.ru_utime+r1.ru_stime-r0.ru_utime-r0.ru_stime,m[0],cib)); print(f"  {v:24} {g:6.1f} G  {b:5.1f} s  cpu {R[v][-1][2]:5.1f} s  RAM {m[0]:5d} Mo  cible {cib} Mo  charge {os.getloadavg()[0]:.1f}",flush=True)
shutil.rmtree(T,True); b=None
for v in V:
    if R[v]:
        x=[min(y[k] for y in R[v]) for k in range(5)]; b=b or x; print(f"{p} {q} {v:24} "+"  ".join(f"{x[k]:.0f} {u} ({100*(x[k]/b[k]-1):+.0f} %)" for k,u in enumerate(("G","s","s CPU","Mo RAM","Mo cible"))))
