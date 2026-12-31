"""memes.py <cible a> <cible b> : les programmes finis ont-ils les mêmes fonctions, de même taille et de mêmes instructions (adresses à part) ?"""
import glob,hashlib,os,re,subprocess,sys
from concurrent.futures import ThreadPoolExecutor
def progs(t): return {os.path.basename(f):f for f in glob.glob(t+"/debug/*") if os.path.isfile(f) and os.access(f,os.X_OK) and not f.endswith((".d",".rlib"))}
FIN=re.compile(r"C(?:s[0-9A-Za-z]*_)?(\d+)_?([A-Za-z_][A-Za-z0-9_]*)$"); N={}
def nu(s):
    # v0 finit par la crate qui a produit l'instance, et c'est la seule chose qui peut changer
    if s not in N:
        m=None
        if s.startswith("_R"):
            for m in re.finditer(r"C(?:s[0-9A-Za-z]*_)?(\d+)_?",s):
                if m.end()+int(m[1])==len(s): break
            else: m=None
        # …ou une abréviation vers cette crate, si le nom l'a déjà citée
        N[s]=s[:m.start()] if m else (re.sub(r"B[0-9A-Za-z]{0,3}_$","",s) if s.startswith("_R") else s)
    return N[s]
def corps(f):
    R={}; h=None; n=None
    for l in subprocess.Popen(["objdump","-d","--no-show-raw-insn","--no-addresses","-j",".text",f],stdout=subprocess.PIPE,text=True,errors="replace").stdout:
        if l.startswith("<") and l.endswith(">:\n"):
            if n: R.setdefault(n,[]).append(h.hexdigest())
            n=nu(l[1:-3]); h=hashlib.md5()
        elif h and l.strip():
            if re.match(r"\s*(nop|int3|xchg +%ax,%ax|data16|cs nop|ud2$)",l): continue  # remplissage entre deux fonctions
            # adresses et décalages vers les données : ils dépendent du placement, pas du code
            h.update(re.sub(r"\$0xf{8,}[0-9a-f]+(?=,%r)|#.*|0x[0-9a-f]+\(%rip\)|-0x[0-9a-f]+\(%rip\)","",re.sub(r"<([^>+]*)(\+0x[0-9a-f]+)?>",lambda m:"<"+nu(m[1])+">",l)).encode())
    if n: R.setdefault(n,[]).append(h.hexdigest())
    return {k:set(v) for k,v in R.items()}
a,b=progs(sys.argv[1]),progs(sys.argv[2]); print(sorted(a)==sorted(b),len(a),"programmes")
def un(n):
    x,y=corps(a[n]),corps(b[n]); c=set(x)&set(y); d=[k for k in c if x[k]!=y[k]]; t=[k for k in d if not x[k]&y[k]]
    return f"{n[:9]}… : {len(x)} fonctions, en plus {len(set(y)-set(x))}, en moins {len(set(x)-set(y))}, copies en plus ou en moins {len(d)-len(t)}, sans aucune copie commune {len(t)} {[k[:90] for k in (list(set(x)^set(y))+t)[:4]]}"
with ThreadPoolExecutor(4) as e:
    for l in e.map(un,sorted(a)): print(l)
