import os,subprocess,sys,time
R=os.path.expanduser("~/.cache/rustc-rapide")
def une(tc,env):
    b=[];
    for _ in range(25):
        t=time.monotonic(); p=subprocess.Popen([f"{R}/tc/{tc}/bin/rustc",*A],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,env={**os.environ,**env}); _,s,r=os.wait4(p.pid,0); b.append((r.ru_utime+r.ru_stime,time.monotonic()-t,r.ru_minflt,r.ru_maxrss//1024))
    return min(x[0] for x in b)*1000,min(x[1] for x in b)*1000,min(x[2] for x in b),min(x[3] for x in b)
open("/tmp/vide.rs","w").write("")
for A in (["-vV"],["--crate-type=lib","--emit=metadata","--out-dir=/tmp/dem","/tmp/vide.rs"]):
    print(" ".join(A)[:40])
    for c in sys.argv[1:]:
        tc,*v=c.split(","); e=dict(x.split("=",1) for x in v)
        if tc=="base": e["LD_LIBRARY_PATH"]=R+"/tc/base/lib"
        print("  %-52s cpu %6.1f ms  mur %6.1f ms  défauts %6d  rss %4d Mo"%((c,)+une(tc,e)))
