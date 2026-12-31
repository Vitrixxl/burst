"""charge.py <perf.data> : lit les échantillons une fois, les garde dans <perf.data>.pkl : (poids, comm, pid, dso feuille, pile de la feuille à la racine)"""
import os,re,subprocess,sys,pickle
R=os.path.expanduser("~/.cache/rustc-rapide")
def charge(f):
    k=f+".pkl"
    if os.path.exists(k) and os.path.getmtime(k)>os.path.getmtime(f): return pickle.load(open(k,"rb"))
    p=subprocess.Popen([R+"/dl/perf/usr/bin/perf","script","-i",f,"--no-inline","-F","comm,pid,period,event,ip,sym,dso"],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,errors="replace",env={**os.environ,"LD_LIBRARY_PATH":R+"/dl/perf/usr/lib"})
    S=[]; cur=None; nom={}
    for l in p.stdout:
        m=re.match(r"(\S.*?)\s+(\d+)\s+(\d+)\s+\S+?:(?:\S*:)?\s*(.*)$",l) if l[:1] not in " \t\n" else None
        if m:
            cur=[int(m[3]),m[1],int(m[2]),"?",[]]; S.append(cur); l="  "+m[4]
            if not m[4].strip(): continue
        m=re.match(r"\s*[0-9a-f]+ (.*) \(([^()]*)\)\s*$",l)
        if m and cur is not None:
            s=re.sub(r"\+0x[0-9a-f]+$","",m[1]); s=re.sub(r"::h[0-9a-f]{16}$","",s); s=nom.setdefault(s,s); d=nom.setdefault(os.path.basename(m[2]),os.path.basename(m[2]))
            if not cur[4]: cur[3]=d
            cur[4].append(s)
    S=[(a,b,c,d,tuple(e)) for a,b,c,d,e in S]; pickle.dump(S,open(k,"wb")); return S
if __name__=="__main__": print(len(charge(sys.argv[1])))
