"""direct.py <entrée.so> <sortie.so> : rend directs les appels et sauts par la GOT dont la cible est dans la même bibliothèque.
ff 15 rel32 (call *GOT) -> 67 e8 rel32 ; ff 25 rel32 (jmp *GOT) -> e9 rel32 90 ; mov GOT(%rip),%r64 -> lea cible(%rip),%r64 (48/4c 8b -> 8d). C'est la réécriture que font ld et mold pour R_X86_64_GOTPCRELX."""
import collections,re,struct,subprocess,sys
f,o=sys.argv[1:3]; b=bytearray(open(f,"rb").read()); L=[]; R={}; D={}
phoff,=struct.unpack_from("<Q",b,32); n,=struct.unpack_from("<H",b,56)
for i in range(n):
    t,fl,off,va,_,fs,_,_=struct.unpack_from("<IIQQQQQQ",b,phoff+56*i)
    if t==1: L.append((va,off,fs))
def fo(a):
    for va,off,fs in L:
        if va<=a<va+fs: return a-va+off
for l in subprocess.Popen(["readelf","--dyn-syms","-W",f],stdout=subprocess.PIPE,text=True).stdout:
    p=l.split()
    # pas les symboles faibles ni les IFUNC
    if len(p)>=8 and p[0][:-1].isdigit() and p[6]!="UND" and p[4]=="GLOBAL" and p[3] in("FUNC","OBJECT"): D[p[7].split("@")[0]]=int(p[1],16)
for l in subprocess.Popen(["readelf","-rW",f],stdout=subprocess.PIPE,text=True).stdout:
    p=l.split()
    if len(p)<4 or not p[2].startswith("R_X86_64_"): continue
    if p[2]=="R_X86_64_RELATIVE": R[int(p[0],16)]=int(p[3],16)
    elif p[2]=="R_X86_64_GLOB_DAT":
        s=p[4].split("@")[0]
        if s in D: R[int(p[0],16)]=D[s]
got=[(int(p[3],16),int(p[3],16)+int(p[5],16)) for l in subprocess.run(["readelf","-SW",f],stdout=subprocess.PIPE,text=True).stdout.splitlines() for p in [re.sub(r"^\s*\[ *\d+\]","",l).split()] if False]
for l in subprocess.run(["readelf","-SW",f],stdout=subprocess.PIPE,text=True).stdout.splitlines():
    m=re.match(r"\s*\[ *\d+\]\s+(\.got)\s+PROGBITS\s+([0-9a-f]+)\s+[0-9a-f]+\s+([0-9a-f]+)",l)
    if m: got.append((int(m[2],16),int(m[2],16)+int(m[3],16)))
C=collections.Counter()
for l in subprocess.Popen(["objdump","-d",f],stdout=subprocess.PIPE,text=True).stdout:
    m=re.match(r"\s*([0-9a-f]+):\t((?:[0-9a-f]{2} )+)\s*\t?(\w+).*\(%rip\).*# ([0-9a-f]+)",l)
    if not m: continue
    a=int(m[1],16); h=bytes.fromhex(m[2]); g=int(m[4],16)
    if not any(x<=g<y for x,y in got): continue
    c=R.get(g); k=fo(a)
    if c is None: C[m[3]+" ailleurs"]+=1; continue
    if len(h)==6 and h[:2]==b"\xff\x15": b[k:k+6]=b"\x67\xe8"+struct.pack("<i",c-(a+6)); C["call"]+=1
    elif len(h)==6 and h[:2]==b"\xff\x25": b[k:k+6]=b"\xe9"+struct.pack("<i",c-(a+5))+b"\x90"; C["jmp"]+=1
    elif len(h)==7 and h[0] in(0x48,0x4c) and h[1]==0x8b and h[2]&0xc7==5: b[k:k+7]=bytes([h[0],0x8d,h[2]])+struct.pack("<i",c-(a+7)); C["mov"]+=1
    else: C["autre "+m[3]]+=1
open(o,"wb").write(b); print("GOT",[(hex(x),hex(y)) for x,y in got],dict(C.most_common(12)))
