"""fin.py <projet> <build|check> <tours> <chaînes…> : mesure fine, un fil par rustc, rustc par rustc : instructions, CPU et RAM de pointe de chaque crate, additionnées. Le bruit des instructions est d'environ 0,1 %."""
import collections,os,shutil,statistics as st,subprocess,sys
H=os.path.expanduser("~/.cache/rustc-rapide"); W=H+"/regard"; p,q,n=sys.argv[1],sys.argv[2].split(),int(sys.argv[3]); V=sys.argv[4:]; T="/dev/shm/regard-f"; F=T+".tsv"; R=collections.defaultdict(list)
if not os.path.exists(W+"/chaque"): subprocess.run(["cc","-O2","-o",W+"/chaque",W+"/chaque.c"],check=True)
for i in range(n):
    for c in (V if i%2==0 else V[::-1]):
        d=f"{W}/tc/{c}" if os.path.isdir(f"{W}/tc/{c}") else f"{H}/tc/{c}"; shutil.rmtree(T,True); open(F,"w").close()
        e={**os.environ,"RUSTC":d+"/bin/rustc","RUSTC_WRAPPER":W+"/chaque","CHAQUE":F,"RUSTC_JOBS_FRONTEND":"1","RUSTFLAGS":"-Clinker-features=-lld","CARGO_MAGASIN":"0","CARGO_SEMIS":"0","CARGO_NET_OFFLINE":"true","CARGO_TERM_COLOR":"never","CARGO_TARGET_DIR":T,"CARGO_PROFILE_RELEASE_LTO":"off"}
        P=subprocess.run(["nice","-n","19",d+"/bin/cargo",*q,"--offline","-j",os.environ.get("J","5")],cwd=f"{W}/bench/{p}",env=e,capture_output=True,text=True,errors="replace")
        if P.returncode: print(c,"ÉCHEC",[l[:160] for l in P.stderr.splitlines() if l.startswith("error")][:5]); continue
        L=[l.rstrip("\n").split("\t") for l in open(F)]; g=sum(float(l[3]) for l in L); s=sum(float(l[4]) for l in L); m=[int(l[5]) for l in L]; rm=int(subprocess.run(f"find {T} -name '*.rmeta' -printf '%s\\n' | awk '{{s+=$1}} END {{print s/1e6}}'",shell=True,capture_output=True,text=True).stdout.split(".")[0] or 0)
        R[c].append((g,s,sum(m)/len(m),max(m),rm)); print(f"  {c:8} {len(L)} rustc  {g:7.2f} G  cpu {s:6.1f} s  RAM moyenne {sum(m)/len(m):6.1f} Mo, la plus grosse {max(m)} Mo  rmeta {rm} Mo",flush=True)
shutil.rmtree(T,True); b=None
for c in V:
    if R[c]:
        x=[st.median(y[k] for y in R[c]) for k in range(5)]; b=b or x; z=getattr(sys,"_z",None) or x; print(f"{p} {' '.join(q)} {c:8} {x[0]:7.2f} G ({100*(x[0]/b[0]-1):+.2f} %, pas {100*(x[0]/z[0]-1):+.2f})  RAM moyenne {x[2]:.1f} ({100*(x[2]/b[2]-1):+.1f} %)  max {x[3]:.0f} ({100*(x[3]/b[3]-1):+.1f} %)  rmeta {x[4]} Mo"); sys._z=x
