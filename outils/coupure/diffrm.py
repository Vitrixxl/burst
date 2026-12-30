"""diffrm.py a b : premières différences entre deux rmeta, avec le texte autour"""
import sys,mmap,re
a,b=(open(x,"rb").read() for x in sys.argv[1:3])
i=24; j=24; n=0; print(len(a),len(b))
def prem(i,j):
    s=1<<16
    while i<len(a) and j<len(b):
        x,y=a[i:i+s],b[j:j+s]
        if x!=y:
            k=next((k for k in range(min(len(x),len(y))) if x[k]!=y[k]),min(len(x),len(y))); return i+k,j+k
        i+=s; j+=s
    return None
while n<int(sys.argv[3]) :
    r=prem(i,j)
    if not r: print("identiques ensuite"); break
    i,j=r; n+=1; print(f"--- {i} / {j}"); 
    for t,p in ((a,i),(b,j)): print("  ",t[max(0,p-24):p].hex(),"|",t[p:p+40].hex(), re.findall(rb"[ -~]{5,}",t[max(0,p-300):p+200])[-4:])
    # resynchronise : la même suite de 24 octets plus loin
    ok=False
    for d in range(1,4000):
        w=a[i+d:i+d+24]; q=b.find(w,max(0,j-3000),j+8000)
        if q>=0 and len(set(w))>6: i+=d; j=q; ok=True; print(f"     repris à +{d}, décalage {j-i}"); break
    if not ok: print("     pas de reprise"); break
