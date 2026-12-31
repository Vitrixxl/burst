"""mes.py <chaîne> <projet> <commande cargo> <passages> <listes…> : dossier neuf, passages alternés : mur, CPU, instructions, RAM propre de pointe (somme des processus, 50 fois par seconde), médianes.
« - » = sans liste. MAG=dossier : magasin remis dans cet état avant chaque passage ; sinon éteint. Un passage pendant lequel les autres ont pris plus de CALME % du CPU est rejeté et refait. Garde les --timings et le CPU de chaque rustc du premier passage calme."""
import collections,os,re,resource,shlex,shutil,statistics as st,subprocess,sys,threading,time
H=os.path.expanduser("~/.cache/rustc-rapide"); W=H+"/regard"; c,p,q,n=sys.argv[1:4]+[int(sys.argv[4])]; V=sys.argv[5:]; T="/dev/shm/regard-m"; J=os.environ.get("J","5"); MAG=os.environ.get("MAG"); d=f"{W}/tc/{c}"; NC=os.cpu_count()
def cpu():
    x=list(map(int,open("/proc/stat").readline().split()[1:9])); return (sum(x)-x[3]-x[4])/os.sysconf("SC_CLK_TCK")
def calme():
    fin=time.monotonic()+900
    while time.monotonic()<fin:
        a=cpu(); time.sleep(4)
        if (cpu()-a)/4/NC*100<float(os.environ.get("CALME","8")): return
def ram(sid):
    t=0
    for x in os.listdir("/proc"):
        if x.isdigit():
            try:
                if int(open(f"/proc/{x}/stat").read().rsplit(")",1)[1].split()[3])==sid: t+=int(re.search(r"RssAnon:\s+(\d+)",open(f"/proc/{x}/status").read())[1])
            except (OSError,TypeError,ValueError,IndexError): pass
    return t//1024
R=collections.defaultdict(list); S=float(os.environ.get("CALME","8")); essais=0
while min(len(R[v]) for v in V)<n and essais<4*n:
    essais+=1
    for v in (V if essais%2 else V[::-1]):
        if len(R[v])>=n: continue
        shutil.rmtree(T,True); open(W+"/lazy.conf","w").write("" if v=="-" else f"LISTES={shlex.quote(W+'/'+v)}\n"); open(W+"/lazy.conf","a").write(f"export CHAQUE=/dev/shm/regard-m.tsv\n"); open("/dev/shm/regard-m.tsv","w").close()
        if MAG: shutil.rmtree(W+"/mag",True); subprocess.run(["cp","-a",MAG,W+"/mag"],check=True)
        calme(); e={**os.environ,"RUSTC":d+"/bin/rustc","RUSTC_WRAPPER":W+"/lazy.sh","RUSTFLAGS":"-Clinker-features=-lld","CARGO_MAGASIN":W+"/mag" if MAG else "0","CARGO_SEMIS":"0","CARGO_NET_OFFLINE":"true","CARGO_TERM_COLOR":"never","CARGO_TARGET_DIR":T,"CARGO_PROFILE_RELEASE_LTO":"off"}
        r0=resource.getrusage(resource.RUSAGE_CHILDREN); a=time.monotonic(); c0=cpu(); m=[0]; fin=threading.Event()
        P=subprocess.Popen(["nice","-n","19",H+"/compte",d+"/bin/cargo",*q.split(),"--timings","--offline","-j",J],cwd=f"{W}/bench/{p}",env=e,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,errors="replace",start_new_session=True)
        def s():
            while not fin.wait(0.02): m[0]=max(m[0],ram(P.pid))
        th=threading.Thread(target=s); th.start(); o=P.communicate()[0]; b=time.monotonic()-a; fin.set(); th.join(); r1=resource.getrusage(resource.RUSAGE_CHILDREN); k=r1.ru_utime+r1.ru_stime-r0.ru_utime-r0.ru_stime
        if P.returncode: print(v,"ÉCHEC",[x[:200] for x in o.splitlines() if x.startswith("error")][:6],flush=True); continue
        g=float(re.search(r"COMPTE ([\d.]+)",o)[1]); autres=100*(cpu()-c0-k)/(b*NC); rejet=autres>S; premier=not rejet and not R[v]; rejet or R[v].append((b,k,g,m[0])); print(f"  {'rejeté' if rejet else '':7}{v:20} {b:6.1f} s  cpu {k:6.1f} s  {g:7.1f} G  RAM {m[0]:5d} Mo  autres {autres:.0f} %",flush=True)
        nom=f"{W}/temps-{p}-{q.split()[-1].strip('-')}-{'sans' if v=='-' else v}"
        if premier: shutil.copy("/dev/shm/regard-m.tsv",nom+".tsv"); shutil.copy(T+"/cargo-timings/cargo-timing.html",nom+".html")
open(W+"/lazy.conf","w").close(); os.remove(W+"/lazy.conf"); shutil.rmtree(T,True); b=None
for v in V:
    if R[v]:
        x=[st.median(y[k] for y in R[v]) for k in range(4)]; z=[(min(y[k] for y in R[v]),max(y[k] for y in R[v])) for k in range(4)]; b=b or x
        print(f"{p} {q} {v:18} "+"  ".join(f"{x[k]:.1f} {u} [{z[k][0]:.0f}–{z[k][1]:.0f}] ({100*(x[k]/b[k]-1):+.1f} %)" for k,u in enumerate(("s","s CPU","G","Mo RAM"))))
