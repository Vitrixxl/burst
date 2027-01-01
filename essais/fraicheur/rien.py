#!/usr/bin/env python3
"""rien.py <cargo avant> <cargo après> <rustc> <projet sous bench/>… [-n N] : ce que coûte une commande quand rien n'a changé. Chacun son dossier de construction et son magasin (le chemin de Cargo fait partie de la clé du magasin), en alternance ; médianes.
Les sources sont copiées dans /tmp, hors du dossier personnel, pour que le rustc-wrapper de la machine ne joue pas."""
import os,re,shutil,statistics as st,subprocess,sys
a=sys.argv[1:]; N=40
if "-n" in a: i=a.index("-n"); N=int(a[i+1]); del a[i:i+2]
R=os.path.expanduser("~/.cache/rustc-rapide"); av,ap,rc=map(os.path.abspath,a[:3]); E={k:v for k,v in os.environ.items() if not k.startswith(("CARGO","RUST"))}
for p in a[3:]:
    W=f"/tmp/rien-{p}"; T=f"{R}/target/rien-{p}"; shutil.rmtree(W,ignore_errors=True); shutil.rmtree(T,ignore_errors=True); os.makedirs(W+"/ch"); shutil.copytree(f"{R}/bench/{p}",W+"/s",ignore=shutil.ignore_patterns("target",".git"),symlinks=True)
    if p=="fleet": shutil.copytree(f"{R}/bench/api",W+"/api",symlinks=True,ignore=shutil.ignore_patterns("node_modules","target"))  # elle en lit des fichiers
    for x in("registry","git"):
        if os.path.exists(os.path.expanduser("~/.cargo/"+x)): os.symlink(os.path.expanduser("~/.cargo/"+x),W+"/ch/"+x)
    e={c:{**E,"CARGO_HOME":W+"/ch","RUSTC":rc,"CARGO_TARGET_DIR":f"{T}/{i}","CARGO_NET_OFFLINE":"true","CARGO_BUILD_JOBS":"6","CARGO_MAGASIN":f"{T}/mag{i}"} for i,c in enumerate((av,ap))}
    def go(c,*q): r=subprocess.run([R+"/compte",c,*q],cwd=W+"/s",env=e[c],capture_output=True,text=True); assert r.returncode==0,r.stderr[-1500:]; m=re.search(r"COMPTE ([\d.]+) Gi\s+mur ([\d.]+) s\s+cpu ([\d.]+)",r.stderr); return float(m[1])*1000,r.stderr
    import time
    for q in(["build","--workspace"],["test","--workspace","--no-run"],["check","--workspace"]):
        go(av,*q); go(ap,*q); time.sleep(2.2); V={av:[],ap:[]}
        for c in(av,ap): x=go(c,*q)[1]; assert "Compiling" not in x and "Checking" not in x,("refait",c,x[-900:])
        for i in range(N):
            for c in((av,ap) if i%2 else (ap,av)):
                t=time.perf_counter(); r=subprocess.run([c,*q,"-q"],cwd=W+"/s",env=e[c],capture_output=True); V[c].append((time.perf_counter()-t)*1000); assert r.returncode==0
        g=[st.median(go(c,*q)[0] for _ in range(5)) for c in(av,ap)]
        print(f"{p:6} {q[0]:6} rien de changé : {st.median(V[av]):7.2f} → {st.median(V[ap]):7.2f} ms (min {min(V[av]):.2f} → {min(V[ap]):.2f}) ; {g[0]:.1f} → {g[1]:.1f} M instructions",flush=True)
        if q[0]=="build":
            subprocess.run("find . -name '*.rs' -exec touch {} +",shell=True,cwd=W+"/s"); x=[]
            for _ in range(3): t=time.perf_counter(); _,z=go(ap,*q); x.append((time.perf_counter()-t)*1000); assert "Compiling" not in z,z[-800:]
            print(f"{p:6} {q[0]:6} toutes les dates changées, Cargo après : {x[0]:.2f} ms, puis {x[1]:.2f}, puis {x[2]:.2f}",flush=True)
    shutil.rmtree(W); shutil.rmtree(T)
