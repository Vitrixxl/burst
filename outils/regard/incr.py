"""incr.py <projet> <build|check> <tours> <chaînes…> : après une modification d'une fonction : instructions, CPU et RAM de pointe des rustc relancés, un fil. Chaque chaîne garde sa cible."""
import collections,json,os,re,shutil,statistics as st,subprocess,sys
H=os.path.expanduser("~/.cache/rustc-rapide"); W=H+"/regard"; p,q,n=sys.argv[1],sys.argv[2],int(sys.argv[3]); V=sys.argv[4:]; F="/dev/shm/regard-i.tsv"; R=collections.defaultdict(list)
E=json.load(open(H+"/projets.json"))[p]["edit"]; f=f"{W}/bench/{p}/{E}"; ref=open(f).read(); m=re.search(r"\n(?:pub(?:\([a-z]+\))? )?(?:async )?fn [^\n;]*\{\n",ref)
def lance(c):
    open(F,"w").close(); d=f"{W}/tc/{c}"; e={**os.environ,"RUSTC":d+"/bin/rustc","RUSTC_WRAPPER":W+"/chaque","CHAQUE":F,"RUSTC_JOBS_FRONTEND":"1","RUSTFLAGS":"-Clinker-features=-lld","CARGO_MAGASIN":"0","CARGO_SEMIS":"0","CARGO_NET_OFFLINE":"true","CARGO_TERM_COLOR":"never","CARGO_TARGET_DIR":f"/dev/shm/regard-i-{c}"}
    P=subprocess.run(["nice","-n","19",d+"/bin/cargo",q,"--offline","-j","5"],cwd=f"{W}/bench/{p}",env=e,capture_output=True,text=True,errors="replace")
    if P.returncode: sys.exit(P.stderr[-600:])
    L=[l.split("\t") for l in open(F)]; return sum(float(l[3]) for l in L),sum(float(l[4]) for l in L),max([int(l[5]) for l in L] or [0]),len(L)
try:
    for c in V:
        open(f,"w").write(ref); lance(c)
        for i in range(n+1):
            open(f,"w").write(ref[:m.end()-1]+f"\n    std::hint::black_box({1000+i}u64); // banc"+ref[m.end()-1:]); x=lance(c)
            if i: R[c].append(x)
        shutil.rmtree(f"/dev/shm/regard-i-{c}",True); print("  ",c,R[c],flush=True)
finally: open(f,"w").write(ref)
b=None
for c in V:
    x=[st.median(y[k] for y in R[c]) for k in range(3)]; b=b or x; print(f"{p} {q} après une modification {c:6} {x[0]:.3f} G ({100*(x[0]/b[0]-1):+.2f} %)  cpu {x[1]:.2f} s  RAM {x[2]} Mo ({100*(x[2]/b[2]-1):+.1f} %)  {R[c][0][3]} rustc")
