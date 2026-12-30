"""charge.py <config> <projet> : build à froid ; cœurs occupés et crates en cours à chaque seconde, puis la chaîne qui a fait attendre la fin"""
import re,subprocess,sys,os
R=os.path.expanduser("~/.cache/rustc-rapide"); L=[]
for l in subprocess.run(["python3",R+"/froid.py",sys.argv[1],sys.argv[2],"2000"],capture_output=True,text=True,cwd=R).stdout.splitlines():
    m=re.match(r"\s+([\d.]+) ->\s+([\d.]+) \(\s*([\d.]+) s, CPU\s+([\d.]+) \+\s+([\d.]+)\)\s+(.*)",l)
    if m: L.append((float(m[1]),float(m[2]),float(m[4])+float(m[5]),m[6]))
L.sort(); fin=max(x[1] for x in L); print(sys.argv[1],len(L),"processus, fin",fin)
for k in range(0,int(fin)+1):
    a=[x for x in L if x[0]<k+1 and x[1]>k]; c=sum(x[2]*max(0,min(x[1],k+1)-max(x[0],k))/max(x[1]-x[0],.01) for x in a); print(f"{k:3d} s : {c:5.1f} cœurs, {len([x for x in a if x[0]<=k+.5<x[1]]):3d} processus   "+", ".join(x[3] for x in sorted(a,key=lambda x:-(min(x[1],k+1)-max(x[0],k)))[:6]))
print("\n".join(f"{x[0]:5.1f} {x[1]:5.1f} {x[1]-x[0]:4.1f} s CPU {x[2]:4.1f} {x[3]}" for x in sorted(L,key=lambda x:x[0]-x[1])[:14]))
# chaîne : en partant du dernier, celui qui a fini (ou dont le rmeta est sorti) juste avant le début de chacun
c=max(L,key=lambda x:x[1]); ch=[c]
while True:
    p=[x for x in L if x[1]<=ch[-1][0]+.06 and x is not ch[-1]]
    if not p or ch[-1][0]<.3: break
    ch.append(max(p,key=lambda x:x[1]))
    if len(ch)>40: break
print("chaîne :"," <- ".join(f"{x[3]} ({x[1]-x[0]:.1f})" for x in ch))
