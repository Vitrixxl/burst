import re,subprocess,sys,collections
sys.argv=["x","a","b"]; exec(open("memes.py").read().split("a,b=progs")[0])
import glob,os
def tous(f,garde=None):
    R=collections.defaultdict(list); n=None; L=[]
    for l in subprocess.Popen(["objdump","-d","--no-show-raw-insn","--no-addresses","-j",".text",f],stdout=subprocess.PIPE,text=True,errors="replace").stdout:
        if l.startswith("<") and l.endswith(">:\n"):
            if n: R[n].append(L)
            n=nu(l[1:-3]); L=[]
        elif re.match(r"\s*(nop|int3|xchg +%ax,%ax|data16|cs nop|ud2$)",l): pass
        elif l.strip(): L.append(re.sub(r"\$0xf{8,}[0-9a-f]+(?=,%r)|#.*|-?0x[0-9a-f]+\(%rip\)","",re.sub(r"<([^>+]*)(\+0x[0-9a-f]+)?>",lambda m:"<"+nu(m[1])+">",l)).strip())
    if n: R[n].append(L)
    return R
p=sorted(glob.glob("cibles/projet-sans/debug/*"),key=os.path.getsize)[int(os.environ.get("N","0"))]; A=tous(p); B=tous(p.replace("sans","avec")); C=collections.Counter(); ex={}
for k in set(A)&set(B):
    a,b=A[k][0],B[k][0]
    if any(x==y for x in A[k] for y in B[k]): continue
    if len(a)!=len(b): t="longueur"
    else:
        d=[(x,y) for x,y in zip(a,b) if x!=y]; r=lambda s:re.sub(r"<.*?>","<>",s)
        t="cible d'appel seulement" if all(r(x)==r(y) for x,y in d) else ("constante" if all(re.sub(r"\$?-?0x[0-9a-f]+","N",r(x))==re.sub(r"\$?-?0x[0-9a-f]+","N",r(y)) for x,y in d) else "instruction")
    C[t]+=1; ex.setdefault(t,[]).append((k,[(x,y) for x,y in zip(a,b) if x!=y][:2],len(a),len(b)))
print(C)
for t,v in ex.items():
    for k,d,x,y in v[:3]: print(t,k[:110],x,y,[tuple(z[:170] for z in q) for q in d])
print("seulement sans :",[k[:150] for k in list(set(A)-set(B))[:5]]); print("seulement avec :",[k[:150] for k in list(set(B)-set(A))[:5]])
