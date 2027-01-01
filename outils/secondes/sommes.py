"""sommes.py <a> <b> : CPU (fil par fil) de chaque étape de LLVM sur les builds communs de deux séries"""
import collections,glob,os,sys
def s(n):
    T=collections.Counter(); C=collections.Counter()
    for f in glob.glob(f"res/{n}-*.tsv"):
        e=os.path.basename(f)[len(n)+1:]
        if not any(os.path.exists(f"res/{m}-{e}") for m in sys.argv[1:] if m!=n): continue
        for l in open(f):
            p,t,a,b,k,x,y=l.split("\t"); T[x]+=int(b)-int(a); C[x]+=1
    return T,C
(A,a),(B,b)=s(sys.argv[1]),s(sys.argv[2])
for k in sorted(set(A)|set(B),key=lambda k:-abs(B[k]-A[k]))[:int(os.environ.get("N","18"))]: print(f"{k:44} {A[k]/1e6:8.1f} s ({a[k]:5}) -> {B[k]/1e6:8.1f} s ({b[k]:5})  {(B[k]-A[k])/1e6:+7.1f}")
