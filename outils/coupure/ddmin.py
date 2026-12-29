import os, re, subprocess, sys, shutil, time
R=os.path.expanduser("~/.cache/rustc-rapide"); sys.path.insert(0,R); from iface import lit
B=f"{R}/tc/{sys.argv[1]}/bin/rustc"; D="/tmp/ddmin"; shutil.rmtree(D,ignore_errors=True); os.makedirs(D); os.chdir(D); M=R+"/essai/coupure/modele/bas/src/"
lib=open(M+"lib.rs").read().replace("mod interne;","").replace("pub mod formes;","").replace('include_str!("texte.txt")','"t"')
# un seul fichier : des blocs séparés par des lignes vides, dans leur module
blocs=[("interne",b) for b in open(M+"interne.rs").read().split("\n\n")]+[("formes",b) for b in open(M+"formes.rs").read().split("\n\n")]+[("",b) for b in lib.split("\n\n")]
blocs=[(m,"\n".join(l for l in b.splitlines() if not l.startswith("//!"))) for m,b in blocs]
ed=(("0\n}","(|| 0)()\n}") if len(sys.argv)<3 else ("-> usize {","-> usize { struct Z(u8); let _ = Z(1);"))
def src(bs,e):
    t=""
    for m in ("interne","formes"):
        c="\n\n".join(b for n,b in bs if n==m); c=c.replace(ed[0],ed[1],1) if e and m=="interne" else c
        t+=f"mod {m} {{\n#![allow(unused)]\n{c}\n}}\n" if m=="interne" else f"pub mod {m} {{\n{c}\n}}\n"
    return "#![allow(unused)]\n"+"\n\n".join(b for n,b in bs if n=="")+"\n"+t
def h(s,n):
    open("s.rs","w").write(s)
    p=subprocess.run([B,"--edition","2024","--crate-name","bas","--crate-type","lib","--emit=metadata,link","-Cdebuginfo=0","-Cmetadata=x","--cap-lints","allow","--out-dir",n,"s.rs"],env=dict(os.environ,RUSTC_INTERFACE_USES=D+"/u"),capture_output=True,text=True)
    return None if p.returncode else lit(n+"/libbas.rmeta")["iface"]
def mauvais(bs):
    a=h(src(bs,False),"a"); return a is not None and (b:=h(src(bs,True),"b")) is not None and a!=b
assert mauvais(blocs), "pas de différence au départ"
fin=time.time()+45; change=True
while change and time.time()<fin:
    change=False
    for i in range(len(blocs)-1,-1,-1):
        if time.time()>fin: break
        c=blocs[:i]+blocs[i+1:]
        if mauvais(c): blocs=c; change=True
print(src(blocs,True))
