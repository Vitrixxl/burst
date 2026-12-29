import os, re, subprocess, sys, shutil
R=os.path.expanduser("~/.cache/rustc-rapide"); sys.path.insert(0,R); from iface import lit
src=open(R+"/essai/coupure/coupure.py").read(); ns={}
exec(src[src.index('L, I, F ='):src.index('# Ce qui se passe entre')], ns); CAS=ns["CAS"]
D="/tmp/diag2"; shutil.rmtree(D, ignore_errors=True); os.makedirs(D)
B=f"{R}/tc/{sys.argv[1]}/bin/rustc"
def rm(edits, n):
    shutil.rmtree(D+"/w", ignore_errors=True); shutil.copytree(R+"/essai/coupure/modele", D+"/w")
    for f,x,y in edits:
        t=open(f"{D}/w/{f}").read(); t = t+y if x is None else t.replace(x,y,1); open(f"{D}/w/{f}","w").write(t)
    e=dict(os.environ, RUSTC_INTERFACE_USES=f"{D}/{n}.uses")
    p=subprocess.run([B,"--edition","2024","--crate-name","bas","--crate-type","lib","--emit=metadata,link","-Cdebuginfo=2","-Cmetadata=x","--cap-lints","allow","--out-dir",f"{D}/{n}","bas/src/lib.rs"],cwd=D+"/w",env=e,capture_output=True,text=True)
    assert p.returncode==0,p.stderr; return lit(f"{D}/{n}/libbas.rmeta")
a=rm([],"base")
extra={"use, même ligne":[("bas/src/lib.rs","use std::fmt::Debug;\n","use std::fmt::Debug; #[allow(unused_imports)] use std::collections::HashSet;\n")],
"fn privée, même ligne":[("bas/src/lib.rs","    x + 1\n}","    x + ajoutee()\n} fn ajoutee() -> i32 { 8 }")],
"const privée, même ligne":[("bas/src/lib.rs","    x + 1\n}","    x + AJOUTEE\n} const AJOUTEE: i32 = 8;")],
"méthode privée, même ligne":[("bas/src/formes.rs","    pub fn somme(","    fn autre(&self) {} pub fn somme(")],
"fermeture dans interne":[("bas/src/interne.rs","    0\n}","    (|| 0)()\n}")],
"println":[("bas/src/lib.rs","    x + 1\n}","    println!(\"{x}\"); x + 1\n}")],
"format":[("bas/src/lib.rs","    x + 1\n}","    let _ = format!(\"{x}\"); x + 1\n}")],
"vec de struct locale":[("bas/src/lib.rs","    x + 1\n}","    struct Z(u8); let _v = vec![Z(1)]; x + 1\n}")],
"assert":[("bas/src/lib.rs","    x + 1\n}","    assert!(x > -99, \"non {x}\"); x + 1\n}")],
"boucle for":[("bas/src/lib.rs","    x + 1\n}","    for i in 0..x { std::hint::black_box(i); } x + 1\n}")]}
for n in ["struct privée ajoutée","méthode privée ajoutée","deux fermetures, deux fichiers","signature privée",*extra]:
    b=rm(extra.get(n) or CAS[n],"m"); x,y=a["faits"],b["faits"]
    print(f"{n:34} interface {'=' if a['iface']==b['iface'] else '≠'}  faits changés {sum(k in y and y[k]!=v for k,v in x.items())} partis {len(x.keys()-y.keys())} nouveaux {len(y.keys()-x.keys())} sur {len(x)}")
