#!/usr/bin/env python3
"""modifs.py <dossier sous bench> <chaîne,chaîne> [-n 12] [-g graine] [-j 10] [--args "build --release"] : la même modification prise au hasard, dans des fichiers différents, avec deux chaînes à la fois. Instructions de tout le build, et le total.
Une seule modification ne dit rien : le coût dépend de la taille du morceau où tombe la fonction."""
import argparse, concurrent.futures as cf, os, random, re, shutil, signal, subprocess, sys
signal.signal(signal.SIGTERM, lambda *_: sys.exit(1)); a=argparse.ArgumentParser(); a.add_argument("p"); a.add_argument("tc"); a.add_argument("-n",type=int,default=12); a.add_argument("-g",type=int,default=5); a.add_argument("-j",type=int,default=10); a.add_argument("--args",default="build --release"); a.add_argument("--racine",default=""); a.add_argument("--tirage",default="",help="change l'empreinte des crates, donc le découpage en morceaux : à faire varier, un seul tirage ne dit rien non plus")
o=a.parse_args(); R=os.path.expanduser("~/.cache/rustc-rapide"); S=f"{R}/bench/{o.p}"; C=o.tc.split(","); N=o.p.replace("/","-"); E={k:v for k,v in os.environ.items() if not k.startswith(("CARGO","RUST"))}|{"CARGO_MAGASIN":"0","CARGO_SEMIS":"0","CARGO_NET_OFFLINE":"true","RUSTC_WRAPPER":"","CARGO_BUILD_RUSTC_WRAPPER":""}; N+="-"+o.tirage
def go(c):
    q=subprocess.run(["nice","-n","19",R+"/compte",f"{R}/tc/{c}/bin/cargo",*o.args.split(),"--offline","-j",str(o.j)],cwd=S,env={**E,"RUSTC":f"{R}/tc/{c}/bin/rustc","CARGO_TARGET_DIR":f"{R}/target/mod-{N}-{c}"},capture_output=True,text=True,errors="replace")
    t=q.stdout+q.stderr; l=next((l for l in t.splitlines() if "COMPTE" in l),""); return float(re.findall(r"[\d.]+",l)[0]) if q.returncode==0 and l else t[-400:]
garde={f"{S}/{x}":open(f"{S}/{x}").read() for x in ("Cargo.toml","Cargo.lock")}
if o.tirage: t=f"{S}/Cargo.toml"; open(t,"w").write(re.sub(r'(?m)^version = "(\d+)\.(\d+)\.\d+"',lambda m: f'version = "{m[1]}.{m[2]}.{o.tirage}"',garde[t],count=1))
F=[f"{d}/{f}" for d,_,fs in os.walk(f"{S}/{o.racine}") if not any(x in d+"/" for x in ("/target/","/vendor/","/.claude/","/tests/","/examples/","/.git/")) for f in fs if f.endswith(".rs") and f!="build.rs" and os.path.getsize(f"{d}/{f}")>4000]; F.sort(); random.Random(o.g).shuffle(F); T=[0]*len(C); n=0; k=100
try:
    with cf.ThreadPoolExecutor(len(C)) as p:
        print("à froid", list(p.map(go,C)), flush=True)
        for f in F:
            s=open(f).read(); h=s[:s.find("#[cfg(test)]")] if "#[cfg(test)]" in s else s; M=list(re.finditer(r"\n(?:    )?(?:pub(?:\([a-z]+\))? )?fn [^\n;]*\{\n",h))
            if len(M)<3: continue
            m=M[len(M)//2]; k+=1; open(f,"w").write(s[:m.end()-1]+f"\n    std::hint::black_box({k}u64);"+s[m.end()-1:])
            try: r=list(p.map(go,C))
            finally: open(f,"w").write(s)
            if not all(isinstance(x,float) for x in r): print("sauté",f[len(S)+1:],[str(x)[-120:] for x in r if not isinstance(x,float)],flush=True); continue
            n+=1; T=[t+x for t,x in zip(T,r)]; print(f"{f[len(S)+1:]:44} "+" ".join(f"{x:7.1f}" for x in r)+f" G  {100*(r[-1]/r[0]-1):+.0f} %",flush=True)
            if n==o.n: break
finally: [open(f,"w").write(x) for f,x in garde.items()]; [shutil.rmtree(f"{R}/target/mod-{N}-{c}",True) for c in C]
print("total "+" ".join(f"{c} {t:.0f}" for c,t in zip(C,T))+f" : {100*(T[-1]/T[0]-1):+.1f} %")
