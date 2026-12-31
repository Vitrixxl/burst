"""perdu.py <chaîne> [chaîne de référence] : aucune erreur ne se perd. Chaque crate passe dans les conditions A et échoue dans les conditions B. La liste vient de A, sans aucun corps demandé ; en B, avec elle, les messages sont ceux d'une compilation sans liste."""
import glob,os,shutil,subprocess,sys
T=os.path.abspath(sys.argv[1]); REF=os.path.abspath(sys.argv[2]) if len(sys.argv)>2 else T; W="/dev/shm/regard-p"; D=["-Cdebug-assertions=on"]; N=["-Cdebug-assertions=off"]
CAS={
"instruction d'un corps":('pub fn f() { #[cfg(not(debug_assertions))] { let _y: u8 = "a"; } }',D,N),
"élément de la crate":('#[cfg(debug_assertions)] fn t() {} pub fn f() { t() }',D,N),
"champ d'une structure":('pub struct S { #[cfg(debug_assertions)] a: u8 } pub fn f(s: &S) -> u8 { s.a }',D,N),
"cfg! dans une longueur":('pub fn f() { let _a: [u8; 1] = [0; if cfg!(debug_assertions) { 1 } else { 2 }]; }',D,N),
"cfg d'une macro, dans un corps":('macro_rules! m { () => { #[cfg(not(debug_assertions))] let _z: u8 = "x"; } } pub fn f() { m!(); }',D,N),
"cfg donné à une macro":('macro_rules! m { ($($t:tt)*) => { $($t)* } } pub fn f() { m! { #[cfg(not(debug_assertions))] let _z: u8 = "x"; } }',D,N),
"fonction faite par une macro":('macro_rules! m { ($n:ident $($t:tt)*) => { pub fn $n() { $($t)* } } } m! { f #[cfg(not(debug_assertions))] let _z: u8 = "x"; } m! { g }',D,N),
"fonction dans une fonction":('pub fn f() { fn g() { #[cfg(not(debug_assertions))] let _z: u8 = "x"; } g() }',D,N),
"méthode, dans une fermeture":('pub struct S; impl S { pub fn f(&self) { let c = || { #[cfg(not(debug_assertions))] let _z: u8 = "x"; }; c() } }',D,N),
"cfg_attr dans un corps":('pub fn f() { #[cfg_attr(not(debug_assertions), derive(Clone))] struct S(N); struct N; let _ = S(N); }',D,N),
"méthode par défaut d'un trait":('pub trait T { fn f(&self) { #[cfg(not(debug_assertions))] let _z: u8 = "x"; } }',D,N),
"emprunt":('pub fn f() { let mut v = vec![1]; let a = &v; #[cfg(not(debug_assertions))] v.push(2); let _ = a.len(); }',D,N),
"cfg choisi à la main":('pub fn f() { #[cfg(neuf)] let _z: u8 = "x"; }',[],["--cfg","neuf"]),
"cfg avec une valeur":('pub fn f() { #[cfg(genre = "b")] let _z: u8 = "x"; }',["--cfg",'genre="a"'],["--cfg",'genre="b"']),
"cfg(feature) : même liste refusée par Cargo":None,
"env!":('pub fn f() { let _: [u8; 1] = [0; env!("PERDU").len()]; }',["PERDU=a"],["PERDU=ab"]),
"option_env!":('pub fn f() { let _: [u8; 1] = [0; if option_env!("PERDU").is_some() { 2 } else { 1 }]; }',[],["PERDU=ab"]),
"débordement à la compilation":('const fn g(x: u8) -> u8 { x + 1 } pub fn f() { let _: [u8; 0] = [0; g(255) as usize]; }',["-Coverflow-checks=off"],["-Coverflow-checks=on"]),
"debug_assert! dans une constante":('const fn g() -> usize { debug_assert!(1 > 2); 1 } pub fn f() { let _: [u8; 1] = [0; g()]; }',N,D),
"jeu d'instructions":('pub fn f() { #[cfg(target_feature = "avx2")] let _z: u8 = "x"; }',[],["-Ctarget-feature=+avx2"]),
"processeur":('pub fn f() { #[cfg(target_feature = "avx2")] let _z: u8 = "x"; }',[],["-Ctarget-cpu=x86-64-v3"]),
"panic":('pub fn f() { #[cfg(panic = "abort")] let _z: u8 = "x"; }',[],["-Cpanic=abort"]),
"édition":('pub fn f() { let gen = 1; let _ = gen; }',["--edition=2021"],["--edition=2024"]),
}
def r(c,src,opts,emit,liste=None,log=None):
    e=dict(os.environ,RUSTC_JOBS_FRONTEND="1"); a=[]
    for o in opts:
        if o[0]!="-" and "=" in o and o.split("=")[0].isupper(): k,v=o.split("=",1); e[k]=v
        else: a.append(o)
    if liste: e["RUSTC_BODIES"]=liste
    if log: e["RUSTC_BODIES_LOG"]=log
    if not any("edition" in x for x in a): a.append("--edition=2021")
    p=subprocess.run([c+"/bin/rustc",src,"--crate-type=rlib","--crate-name=dep","--cap-lints=allow","--emit="+emit,"--out-dir",W+"/o",*a],env=e,capture_output=True,text=True); return p.returncode,p.stderr
faux=n=0
for nom,c in CAS.items():
    if not c: continue
    src,A,B=c
    for emit in("metadata","metadata,link"):
        shutil.rmtree(W,True); os.makedirs(W+"/j"); open(W+"/dep.rs","w").write(src+"\n"); n+=1
        a=r(T,W+"/dep.rs",A,"metadata,link",log=W+"/j"); assert a[0]==0,(nom,a); L=[]
        for l in open(glob.glob(W+"/j/*")[0]):
            x,_,y=l.rstrip("\n").partition(" ")
            if x=="K": L.append("known "+y.split()[1])
            elif x=="O": u,v=y.split(" ",1); L+=["checks "+u,"target "+v]
            elif x in "GIV": L.append({"G":"cfg ","I":"in ","V":"env "}[x]+y)
        open(W+"/l","w").write("\n".join(L)+"\n"); memes=r(T,W+"/dep.rs",A,emit,W+"/l"); sans=r(REF,W+"/dep.rs",B,emit); avec=r(T,W+"/dep.rs",B,emit,W+"/l")
        assert sans[0]!=0,(nom,"n'échoue pas en B"); saute=sum(l.startswith("known") for l in L)
        if memes[0]!=0 or avec!=sans: faux+=1; print("PERDU",nom,emit,memes,"\n sans:",sans[1][:300],"\n avec:",avec[1][:300])
shutil.rmtree(W,True); print(f"{n} cas, {faux} erreurs perdues ou changées"); sys.exit(bool(faux))
