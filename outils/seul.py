"""seul.py [variantes VAR=val+VAR=val...] : une crate dont la commande a été notée (note.sh), relancée seule : temps, CPU, RAM propre de pointe"""
import subprocess,sys,os,re,time,resource
S="/tmp/claude-1000/seul/"; cmd=[x.decode() for x in open(S+"cmd","rb").read().split(b"\0")[:-1]]; env0=dict(x.split("=",1) for x in open(S+"env",errors="replace").read().split("\0") if "=" in x); cwd=open(S+"pwd").read().strip()
for k in ("CARGO_MAKEFLAGS","MAKEFLAGS","MFLAGS","RUSTC_JOBS_FRONTEND"): env0.pop(k,None)
for v in sys.argv[1:]:
    e={**env0}; pre=[]; r=cmd[:]
    for x in v.split("+"):
        if x.startswith("coeurs="): pre=["taskset","-c",x[7:]]
        elif x.startswith("tc="): r[0]=os.path.expanduser(f"~/.cache/rustc-rapide/tc/{x[3:]}/bin/rustc")
        elif "=" in x: e.update([x.split("=",1)])
    R=[]
    for _ in range(2):
        a=resource.getrusage(resource.RUSAGE_CHILDREN); t=time.time(); p=subprocess.Popen(pre+r,env=e,cwd=cwd,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); m=0
        while p.poll() is None:
            try: m=max(m,int(re.search(r"RssAnon:\s+(\d+)",open(f"/proc/{p.pid}/status").read())[1]))
            except (OSError,TypeError): pass
            time.sleep(.004)
        b=resource.getrusage(resource.RUSAGE_CHILDREN); R.append((m//1024,round(time.time()-t,2),round(b.ru_utime+b.ru_stime-a.ru_utime-a.ru_stime,1),p.returncode))
    print(f"{v:75} RAM {[x[0] for x in R]} Mo  {min(x[1] for x in R)} s  CPU {min(x[2] for x in R)} s  code {R[0][3]}",flush=True)
