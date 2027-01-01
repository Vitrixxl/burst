#!/usr/bin/env python3
"""voisins.py <cargo> <rustc> [-n suites] [-p pas] [-j N] [-g graine] : plusieurs worktrees d'un même dépôt, des modifications et des builds au hasard, souvent sans reconstruire entre les deux, parfois avec des
fichiers plus vieux que ceux qu'ils remplacent (rsync -a, tar). Les valeurs sont prises dans un petit ensemble : le même contenu revient souvent, ici ou chez un voisin. Ce que le programme doit afficher est calculé d'après
les sources. On y trouve tout ce qui dépend d'autre chose que de son code : scripts qui surveillent un fichier, un dossier, un fichier hors du paquet ou une variable, macros qui lisent ou listent sans le dire, et,
une suite sur deux, le magasin avec une crate du registre qui surveille un dossier. Ce que personne n'a déclaré peut rester ancien dans un dossier déjà construit, comme avec le Cargo officiel, mais jamais dans un neuf,
ni après qu'un fichier de la crate ou d'une crate dont elle dépend a reçu une nouvelle date : l'officiel recompile alors, et ses macros relisent tout.
On compte ce qui vient vraiment d'un voisin : si c'est zéro, l'essai ne prouve rien."""
import argparse,concurrent.futures as cf,os,random,re,shutil,subprocess,sys,tempfile,time
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),"../magasin")); import registre as Re
a=argparse.ArgumentParser(); a.add_argument("cargo"); a.add_argument("rustc"); a.add_argument("-n",type=int,default=12); a.add_argument("-p",type=int,default=25); a.add_argument("-j",type=int,default=5); a.add_argument("-g",type=int,default=1); a.add_argument("--seule",type=int); a.add_argument("--garde",action="store_true"); o=a.parse_args()
H=os.path.expanduser("~"); BASE=tempfile.mkdtemp(prefix="voisins-",dir=H+"/.cache/rustc-rapide/target"); CARGO,RUSTC=map(os.path.abspath,(o.cargo,o.rustc))
# liste un dossier et ses sous-dossiers, sans les fichiers cachés : noms et contenus
LISTE='fn liste(d: std::path::PathBuf) -> String { let mut v = vec![]; let mut a = vec![d.clone()]; while let Some(x) = a.pop() { for e in std::fs::read_dir(x).unwrap() { let p = e.unwrap().path(); if p.is_dir() { v.push(format!("{}/", p.strip_prefix(&d).unwrap().display())); a.push(p) } else if !p.file_name().unwrap().to_str().unwrap().starts_with(\'.\') { v.push(format!("{}={}", p.strip_prefix(&d).unwrap().display(), std::fs::read_to_string(&p).unwrap().trim())) } } } v.sort(); v.join(",") }\n'
MACROS=LISTE+'''use proc_macro::TokenStream; fn ici(n: TokenStream) -> std::path::PathBuf { std::path::Path::new(&std::env::var("CARGO_MANIFEST_DIR").unwrap()).join(n.to_string().trim_matches('"')) } fn dit(t: &str) -> TokenStream { format!("{t:?}").parse().unwrap() }
#[proc_macro] pub fn liste_de(t: TokenStream) -> TokenStream { dit(&liste(ici(t))) }
#[proc_macro] pub fn lu(t: TokenStream) -> TokenStream { dit(std::fs::read_to_string(ici(t)).unwrap().trim()) }
#[proc_macro] pub fn var(t: TokenStream) -> TokenStream { dit(&std::env::var(t.to_string()).unwrap_or("rien".into())) }
'''
DEHORS=LISTE+'fn main() { println!("cargo:rerun-if-env-changed=DOSSIER_DEHORS"); let d = std::env::var("DOSSIER_DEHORS").unwrap(); println!("cargo:rerun-if-changed={d}"); println!("cargo:rustc-env=D={}", liste(d.into())); }'
Re.CRATES={"dehors":dict(build=DEHORS,src='pub const V: &str = env!("D");'),"simple":dict(src="pub fn v() -> u32 { 5 }")}
F={"bas/src/lib.rs":'mod m;\npub use m::*;\n#[inline]\npub fn i() -> u32 { <bi> }\npub const C: u32 = <bc>;\npub fn t() -> &\'static str { include_str!("t.txt").trim() }\npub fn g<T: std::fmt::Display>(t: T) -> String { format!("{t}+<bg>") }\n',"bas/src/t.txt":"t<bt>\n",
"milieu/src/lib.rs":'pub fn s() -> String { format!("m<me>:{},{},{},{}", bas::v(), bas::i(), bas::C, bas::t()) }\n',"haut/src/lib.rs":'pub fn tout() -> String { format!("h<hf>[{}][{}]", milieu::s(), bas::g(<hg>)) }\n',
"genere/build.rs":LISTE+'fn main() { println!("cargo:rerun-if-changed=d.txt"); println!("cargo:rerun-if-changed=build.rs"); println!("cargo:rerun-if-changed=mig"); let d = std::fs::read_to_string("d.txt").unwrap(); std::fs::write(std::path::Path::new(&std::env::var("OUT_DIR").unwrap()).join("g.rs"), format!("pub const G: &str = {:?};", format!("{} {}", d.trim(), liste("mig".into())))).unwrap(); }\n',"genere/src/lib.rs":'include!(concat!(env!("OUT_DIR"), "/g.rs"));\npub const N: u32 = <gn>;\n',"genere/d.txt":"d<gd>\n","genere/mig/.garde":"",
"macros/src/lib.rs":MACROS,"lit/src/lib.rs":'pub const L: &str = macros::liste_de!("mig");\npub const N: &str = macros::lu!("note.txt");\npub const M: &str = macros::var!(VAR_MACRO);\npub fn b() -> u32 { bas::v() }\n',"lit/note.txt":"n<ln>\n","lit/mig/.garde":"",
"loin/build.rs":'fn main() { println!("cargo:rerun-if-changed=../commun/x.txt"); println!("cargo:rustc-env=X={}", std::fs::read_to_string("../commun/x.txt").unwrap().trim()); }\n',"loin/src/lib.rs":'pub const X: &str = env!("X");\npub const Y: &str = include_str!("../../commun/y.txt");\n',"commun/x.txt":"x<cx>\n","commun/y.txt":"y<cy>",
"tait/build.rs":'fn main() { println!("cargo:rerun-if-changed=build.rs"); println!("cargo:rustc-env=T={}", std::fs::read_to_string("cache.txt").unwrap().trim()); }\n',"tait/src/lib.rs":'pub const T: &str = env!("T");\n',"tait/cache.txt":"c<tc>\n",
"envi/build.rs":'fn main() { println!("cargo:rerun-if-env-changed=VAR_SCRIPT"); println!("cargo:rustc-env=S={}", std::env::var("VAR_SCRIPT").unwrap_or("rien".into())); }\n',"envi/src/lib.rs":'pub const S: &str = env!("S");\npub const O: Option<&str> = option_env!("VAR_LUE");\n',
"prog/src/main.rs":'fn main() { println!("{}", ["p<pp>".to_string(), haut::tout(), genere::G.into(), genere::N.to_string(), lit::L.into(), lit::N.into(), lit::M.into(), { lit::b(); loin::X.into() }, loin::Y.into(), tait::T.into(), envi::S.into(), envi::O.unwrap_or("rien").into()<fin>].join(" | ")); }\n#[test] fn t() { println!("essai <pt>"); main() }\n'}
DEP={"bas":[],"milieu":["bas"],"haut":["milieu","bas"],"genere":[],"macros":[],"lit":["macros","bas"],"loin":[],"tait":[],"envi":[],"prog":["haut","genere","lit","loin","tait","envi"]}
# clés des dossiers : deux fichiers qui peuvent manquer, et un qui change de nom ; bm : où est le module de bas ; bv : ce qu'il vaut
DOS={"genere/mig":("ga","gb","gx"),"lit/mig":("la","lb","lx")}
CLES=sorted((set(re.findall(r"<([a-z]{2})>"," ".join(F.values())))|{"bm","bv"}|{k for t in DOS.values() for k in t}))
def dossier(p,t,v):
    a,b,x=(v[k] for k in t); r={f"{p}/n{x}.sql":"fixe\n"}
    if a: r[f"{p}/1.sql"]=f"a{a}\n"
    if b: r[f"{p}/sous/2.sql"]=f"b{b}\n"
    return r
def liste(p,t,v): return ",".join(sorted([f"{k[len(p)+1:]}={c.strip()}" for k,c in dossier(p,t,v).items()]+["sous/"]*bool(v[t[1]])))
def fichiers(v,mag):
    w=dict(v,fin=", dehors::V.into(), simple::v().to_string()" if mag else ""); r={p:re.sub(r"<([a-z]{2,3})>",lambda m:str(w[m[1]]),t) for p,t in F.items()}
    r["bas/src/m/mod.rs" if v["bm"]==1 else "bas/src/m.rs"]=f"pub fn v() -> u32 {{ p() }}\nfn p() -> u32 {{ {v['bv']} }}\n"
    for p,t in DOS.items(): r.update(dossier(p,t,v))
    return r
def attendu(v,env,e):
    """Chaque champ, avec vrai pour ceux qui peuvent rester anciens dans un dossier déjà construit."""
    r=[(f"p{v['pp']}",0),(f"h{v['hf']}[m{v['me']}:{v['bv']},{v['bi']},{v['bc']},t{v['bt']}][{v['hg']}+{v['bg']}]",0),(f"d{v['gd']} {liste('genere/mig',DOS['genere/mig'],v)}",0),(str(v["gn"]),0),(liste("lit/mig",DOS["lit/mig"],v),1),(f"n{v['ln']}",1),(env.get("VAR_MACRO","rien"),1),(f"x{v['cx']}",0),(f"y{v['cy']}",0),(f"c{v['tc']}",1),(env.get("VAR_SCRIPT","rien"),0),(env.get("VAR_LUE","rien"),0)]
    return r+([(liste("",("a","b","x"),e),0),("5",0)] if e else [])
def relus(t):
    """Les champs que l'officiel relit après une nouvelle date sur ces fichiers."""
    return ({4,5,6} if t&{"lit/src/lib.rs","macros/src/lib.rs","bas/src/lib.rs","bas/src/t.txt","bas/src/m.rs","bas/src/m/mod.rs"} else set())|({9} if "tait/build.rs" in t else set())
def suite(n):
    r=random.Random(o.g*1000+n); D=f"{BASE}/{n}"; os.makedirs(D+"/ch"); release=n%3==2; mag=n%2==1
    env={k:v for k,v in os.environ.items() if not k.startswith(("CARGO","RUST","GIT"))}; env.update(CARGO_HOME=D+"/ch",RUSTC=RUSTC,CARGO_NET_OFFLINE="true",CARGO_TERM_COLOR="never",CARGO_BUILD_JOBS="2",LC_ALL="C",CARGO_BUILD_RUSTC_WRAPPER=D+"/note.sh",NOTE=D+"/note",CARGO_LOG="cargo::compiler::semis=debug,cargo::compiler::fingerprint=debug",GIT_CONFIG_GLOBAL="/dev/null",GIT_AUTHOR_NAME="x",GIT_AUTHOR_EMAIL="x",GIT_COMMITTER_NAME="x",GIT_COMMITTER_EMAIL="x",DOSSIER_DEHORS=D+"/dehors")
    open(D+"/note.sh","w").write('#!/bin/sh\ncase "$*" in *"--crate-name ___"*) ;; *--crate-name*) echo x >> "$NOTE";; esac\nexec "$@"\n'); os.chmod(D+"/note.sh",0o755)
    if mag: Re.registre(D+"/registre"); open(D+"/ch/config.toml","w").write(f'[source.crates-io]\nreplace-with = "ici"\n[source.ici]\nlocal-registry = "{D}/registre"\n')
    else: env["CARGO_MAGASIN"]="0"
    def sh(c,d): q=subprocess.run(c,shell=True,cwd=d,env=env,capture_output=True,text=True); assert q.returncode==0,q.stderr[-900:]; return q.stdout
    def ecrit(q,x,vieux):
        os.makedirs(os.path.dirname(q),exist_ok=True); t=q+".neuf" if r.random()<.5 else q; open(t,"w").write(x)
        if vieux: os.utime(t,(1.6e9+r.randrange(9),)*2)
        if t!=q: os.rename(t,q)
    def dates(d,vieux):
        if vieux and r.random()<.5: os.utime(d,(1.6e9+r.randrange(9),)*2)
    def vide(x,d):  # git ne garde pas les dossiers vides
        if os.path.basename(x) in ("sous","m") and not os.listdir(x): os.rmdir(x); d.discard(x); d.add(os.path.dirname(x))
    def pose(w,v,vieux=False,touche=True):
        """Met les fichiers de cet état ; la plupart de ceux qui sont déjà bons ne sont pas touchés."""
        V_=fichiers(v,mag); d=set()
        for p,x in V_.items():
            q=f"{w}/{p}"
            if os.path.exists(q) and open(q).read()==x and (not touche or r.random()<.9): continue
            ecrit(q,x,vieux); d.add(os.path.dirname(q))
            (touches.setdefault(w,set()).discard if vieux else touches.setdefault(w,set()).add)(p)
        for p in ["bas/src",*DOS]:
            for ou,_,fs in os.walk(f"{w}/{p}"):
                for f in fs:
                    if os.path.relpath(f"{ou}/{f}",w) not in V_: os.remove(f"{ou}/{f}"); d.add(ou)
        for x in list(d): vide(x,d)
        for x in d: dates(x,vieux)
    def dehors(e,vieux):
        V_={f"{D}/dehors{k}":x for k,x in dossier("",("a","b","x"),e).items()}
        for ou,_,fs in os.walk(D+"/dehors"):
            for f in fs:
                if f"{ou}/{f}" not in V_: d={ou}; os.remove(f"{ou}/{f}"); vide(ou,d); [dates(x,vieux) for x in d]
        for q,x in V_.items():
            if not os.path.exists(q) or open(q).read()!=x: ecrit(q,x,vieux); dates(os.path.dirname(q),vieux)
    touches={}  # par worktree, les fichiers qui ont reçu une nouvelle date
    W=[D+"/principal"]; V=[{k:0 for k in CLES}]; pose(W[0],V[0]); ext=dict(a=0,b=0,x=0) if mag else None
    if mag: dehors(ext,False)
    for c,ds in DEP.items(): open(f"{W[0]}/{c}/Cargo.toml","w").write(f'[package]\nname = "{c}"\nversion = "0.1.0"\nedition = "2021"\n'+("[lib]\nproc-macro = true\n" if c=="macros" else "")+"[dependencies]\n"+"".join(f'{d} = {{ path = "../{d}" }}\n' for d in ds)+('dehors = "1"\nsimple = "1"\n' if mag and c=="prog" else ""))
    open(W[0]+"/Cargo.toml","w").write(f'[workspace]\nresolver = "2"\nmembers = {list(DEP)}\n'.replace("'",'"')+('[profile.release]\nincremental = true\n' if n%6==5 else "")); open(W[0]+"/.gitignore","w").write("target\n"); sh(f'"{CARGO}" generate-lockfile --offline; git init -q . && git add -A && git commit -qm x',W[0])
    J=[]; anciens=[{}]; imports=lances=builds=remplacees=neufs=0; vars_={}
    def neuf(j):
        """Un worktree de plus, sur ce qu'il y a en ce moment dans un autre, que celui-ci ait été reconstruit ou non."""
        w=f"{D}/w{len(W)}"; sh(f"git add -A; git commit -qm y --allow-empty; git worktree add -q --detach {w}",W[j]); W.append(w); V.append(dict(V[j])); anciens.append({}); J.append(f"{len(W)-1}<<{j}")
    neuf(0)
    for pas in range(o.p):
        i=r.randrange(len(W)); q=r.random(); vieux=r.random()<.4
        if q<.55:
            for _ in range(r.choice((1,1,2,3))): k=r.choice(CLES); V[i][k]=r.randrange(3); J.append(f"{i}:{k}={V[i][k]}{'v' if vieux else ''}")
            pose(W[i],V[i],vieux)
            if r.random()<.45: continue
        elif q<.72: j=r.choice([x for x in range(len(W)) if x!=i]); V[i]=dict(V[j]); pose(W[i],V[i],vieux); J.append(f"{i}<-{j}{'v' if vieux else ''}")
        elif q<.8: sh(f'"{CARGO}" clean -q',W[i]); anciens[i]={}; J.append(f"{i}:clean")
        elif q<.93 and len(W)<8: neuf(i); i=len(W)-1
        if mag and r.random()<.15: k=r.choice("abx"); ext[k]=r.randrange(3); dehors(ext,vieux); J.append(f"dehors:{k}={ext[k]}{'v' if vieux else ''}")
        if r.random()<.15:
            k=r.choice(("VAR_MACRO","VAR_SCRIPT","VAR_LUE")); x=r.choice(("rien","un","deux")); J.append(f"{k}={x}"); vars_.pop(k,0)
            if x!="rien": vars_[k]=x
        mode=r.choice(["build","build","build","build","check","test --no-run"])+(" --release" if release else ""); E=env|vars_; open(env["NOTE"],"w").close(); neufs+=not os.path.exists(W[i]+"/target")
        if r.random()<.1:  # un build tué en route : ce qui était fini l'est, avec ce qu'il y avait à ce moment-là
            q=subprocess.Popen(f'exec "{CARGO}" {mode}',shell=True,cwd=W[i],env=E,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True)
            try: q.wait(r.choice((.05,.1,.2,.4,.8,1.5)))
            except subprocess.TimeoutExpired: os.killpg(q.pid,9); q.wait()
            J.append(f"{i}:{mode} tué"); juste=attendu(V[i],vars_,ext); lus=relus(touches.pop(W[i],set())) if not mode.startswith("check") else set()
            for k,(x,peut) in enumerate(juste):
                if peut: anciens[i][k]=({x}|(anciens[i].get(k,set()) if k not in lus else set()))
            if r.random()<.6: continue
        c=subprocess.run(f'"{CARGO}" {mode}',shell=True,cwd=W[i],env=E,capture_output=True,text=True); l=len(open(env["NOTE"]).readlines()); m=re.findall(r"(\d+) units come from",c.stderr); imports+=sum(map(int,m)); remplacees+=sum(map(int,re.findall(r"and (\d+) of them were stale",c.stderr))); lances+=l; builds+=1; J.append(f"{i}:{mode}={l}{'+'+m[0] if m else ''}")
        open(f"{D}/build-{pas}.txt","w").write(c.stderr); faux=None; juste=attendu(V[i],vars_,ext)
        if mode.startswith("check"):  # il a ses propres unités, sauf les scripts
            if "tait/build.rs" in touches.get(W[i],()): touches[W[i]].discard("tait/build.rs"); anciens[i][9]=set()
            anciens[i].setdefault(9,set()).add(juste[9][0])
        else:
            lus=relus(touches.pop(W[i],set()))
            for k,(x,peut) in enumerate(juste):
                if peut: anciens[i][k]=({x} if k in lus else anciens[i].get(k,set())|{x})
        if c.returncode: faux="le build échoue\n"+c.stderr[-1500:]
        elif mode.startswith("build"):
            s=subprocess.run([f"{W[i]}/target/{'release' if release else 'debug'}/prog"],capture_output=True,text=True).stdout.strip().split(" | ")
            mauvais=[(k,x,y) for k,(x,(y,peut)) in enumerate(zip(s,juste)) if x!=y and not (peut and x in anciens[i][k])]
            if mauvais or len(s)!=len(juste): faux="PROGRAMME FAUX"+"".join(f"\n   champ {k} : obtenu {x!r}, juste {y!r}" for k,x,y in mauvais)
            else:
                for k,(x,(y,peut)) in enumerate(zip(s,juste)):
                    if peut: anciens[i][k]={x}
        if not faux:
                open(env["NOTE"],"w").close(); c=subprocess.run(f'"{CARGO}" {mode}',shell=True,cwd=W[i],env=E,capture_output=True,text=True); z=len(open(env["NOTE"]).readlines())
                if z: faux=f"refait pour rien : {z} rustc au second build\n"+"\n".join(x[:330] for x in c.stderr.splitlines() if re.search(r"stale|dirty:|newer than|macro would|has changed|Compiling",x))[:2500]
        if faux: return n,f"suite {n}, pas {pas} : {faux}\n   {' '.join(J)}\n   {D}",builds,lances,imports,remplacees,neufs
    if not o.garde: shutil.rmtree(D,ignore_errors=True)
    return n,None,builds,lances,imports,remplacees,neufs
def sure(n):
    try: return suite(n)
    except Exception as e: import traceback; return n,f"suite {n} : l'essai a planté\n"+traceback.format_exc()[-1500:],0,0,0,0,0
t=time.time(); R=[]
with cf.ThreadPoolExecutor(o.j) as ex:
    for x in ex.map(sure,range(o.n) if o.seule is None else [o.seule]):
        R.append(x)
        if x[1]: print("RATÉ",x[1],flush=True)
rates=sum(bool(x[1]) for x in R); im=sum(x[4] for x in R); print(f"{len(R)} suites, {sum(x[2] for x in R)} builds dont {sum(x[6] for x in R)} dans un dossier vide, {sum(x[3] for x in R)} rustc lancés, {im} unités venues d'un voisin dont {sum(x[5] for x in R)} à la place d'une périmée, {rates} ratées, {time.time()-t:.0f} s")
if not rates and not o.garde: shutil.rmtree(BASE,ignore_errors=True)
sys.exit(bool(rates) or not im)
