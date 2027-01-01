#!/usr/bin/env python3
"""fraicheur.py <cargo> <rustc> [-j N] [-k filtre] [--ancien <cargo>] [--garde] : ce qui a changé est recompilé, et rien d'autre, quelles que soient les dates.
Après chaque situation, le programme est comparé à celui d'un build à froid du même dossier. On compte aussi les rustc et les scripts relancés : « au plus » (rien n'est refait pour rien).
Chaque cas tourne en build et en --release, avec et sans semis, dans un dossier temporaire avec son propre CARGO_HOME. --ancien : une autre version de Cargo, pour passer de l'une à l'autre."""
import argparse,concurrent.futures as cf,os,re,shutil,subprocess,sys,tempfile,time,traceback
a=argparse.ArgumentParser(); a.add_argument("cargo"); a.add_argument("rustc"); a.add_argument("-j",type=int,default=4); a.add_argument("-k",default=""); a.add_argument("--ancien"); a.add_argument("--garde",action="store_true"); o=a.parse_args()
if o.ancien: o.ancien=os.path.abspath(o.ancien)
H=os.path.expanduser("~"); BASE=tempfile.mkdtemp(prefix="fraicheur-",dir=os.environ.get("FRAICHEUR_TMP") or H+"/.cache/rustc-rapide/target"); CARGO=os.path.abspath(o.cargo); RUSTC=os.path.abspath(o.rustc)
PROG='''#[path = "../../commun/partage.rs"] mod partage;
mod aussi;
include!(concat!(env!("OUT_DIR"), "/genere.rs"));
fn main() {
    println!("bas={} {}", bas::valeur(), bas::texte().trim());
    println!("octets={:?}", bas::OCTETS);
    println!("partage={} {}", partage::P, include_str!("../../commun/texte.txt").trim());
    println!("aussi={} genere={} auto={}", aussi::A, GENERE, auto::AUTO);
    println!("var={:?}", option_env!("ESSAI_VAR"));
    println!("dossier={}", env!("CARGO_MANIFEST_DIR").rsplit('/').nth(1).unwrap());
}
'''
def ecrit(p,t,**k):
    os.makedirs(os.path.dirname(p),exist_ok=True); open(p,"wb").write(t if isinstance(t,bytes) else t.encode())
def projet(d):
    ecrit(d+"/Cargo.toml",'[workspace]\nmembers = ["bas", "prog", "auto"]\nresolver = "2"\n'); ecrit(d+"/.gitignore","target*\n")
    ecrit(d+"/bas/Cargo.toml",'[package]\nname = "bas"\nversion = "0.1.0"\nedition = "2021"\n'); ecrit(d+"/bas/src/lib.rs",'mod interne;\npub fn valeur() -> u32 { interne::V }\npub fn texte() -> &\'static str { include_str!("texte.txt") }\npub const OCTETS: &[u8] = include_bytes!("octets.bin");\n'); ecrit(d+"/bas/src/interne.rs","pub const V: u32 = 100;\n"); ecrit(d+"/bas/src/texte.txt","texte-a\n"); ecrit(d+"/bas/src/octets.bin",b"\xff\xfe\x01\x02")
    ecrit(d+"/prog/Cargo.toml",'[package]\nname = "prog"\nversion = "0.1.0"\nedition = "2021"\n[dependencies]\nbas = { path = "../bas" }\nauto = { path = "../auto" }\n'); ecrit(d+"/prog/src/main.rs",PROG); ecrit(d+"/prog/src/aussi.rs","pub const A: u32 = 200;\n")
    ecrit(d+"/prog/build.rs",'''use std::fs;
fn main() {
    println!("cargo:rerun-if-changed=donnees.txt"); println!("cargo:rerun-if-changed=dossier"); println!("cargo:rerun-if-changed=build.rs");
    let mut n: Vec<String> = fs::read_dir("dossier").unwrap().map(|e| { let p = e.unwrap().path(); format!("{}:{}", p.file_name().unwrap().to_str().unwrap(), fs::read_to_string(&p).unwrap().trim()) }).collect(); n.sort();
    let t = format!("{} {}", fs::read_to_string("donnees.txt").unwrap().trim(), n.join(","));
    fs::write(format!("{}/genere.rs", std::env::var("OUT_DIR").unwrap()), format!("const GENERE: &str = {t:?};")).unwrap();
    fs::OpenOptions::new().create(true).append(true).open(std::env::var("NOTE").unwrap()).and_then(|mut f| std::io::Write::write_all(&mut f, b"script:prog\\n")).unwrap();
}
'''); ecrit(d+"/prog/donnees.txt","donnees-a\n"); ecrit(d+"/prog/dossier/un.txt","un-a\n"); ecrit(d+"/prog/dossier/deux.txt","deux-a\n")
    ecrit(d+"/auto/Cargo.toml",'[package]\nname = "auto"\nversion = "0.1.0"\nedition = "2021"\n'); ecrit(d+"/auto/src/lib.rs",'pub const AUTO: &str = env!("AUTO_LU");\n'); ecrit(d+"/auto/lu.txt","auto-a\n")
    ecrit(d+"/auto/build.rs",'''fn main() {
    println!("cargo:rustc-env=AUTO_LU={}", std::fs::read_to_string("lu.txt").unwrap().trim());
    std::fs::OpenOptions::new().create(true).append(true).open(std::env::var("NOTE").unwrap()).and_then(|mut f| std::io::Write::write_all(&mut f, b"script:auto\\n")).unwrap();
}
'''); ecrit(d+"/commun/partage.rs","pub const P: u32 = 300;\n"); ecrit(d+"/commun/texte.txt","commun-a\n")
class Faux(Exception): pass
class Cas:
    def __init__(s,nom,release,semis):
        s.dir=f"{BASE}/{nom}-{'r' if release else 'd'}{'s' if semis else 'n'}"; os.makedirs(s.dir+"/ch"); s.q=["build"]+(["--release"] if release else []); s.p="release" if release else "debug"; s.n=0; s.journal=[]
        s.env={k:v for k,v in os.environ.items() if not k.startswith(("CARGO","RUST","GIT","ESSAI"))}
        s.env.update(CARGO_HOME=s.dir+"/ch",RUSTC=RUSTC,CARGO_NET_OFFLINE="true",CARGO_TERM_COLOR="never",CARGO_BUILD_JOBS="2",LC_ALL="C",NOTE=s.dir+"/note",CARGO_BUILD_RUSTC_WRAPPER=s.dir+"/enrobe",CARGO_MAGASIN="0",GIT_CONFIG_GLOBAL="/dev/null",GIT_AUTHOR_NAME="x",GIT_AUTHOR_EMAIL="x",GIT_COMMITTER_NAME="x",GIT_COMMITTER_EMAIL="x")
        if not semis: s.env["CARGO_SEMIS"]="0"
        ecrit(s.dir+"/enrobe",'#!/bin/sh\nn=; for a in "$@"; do [ "$p" = --crate-name ] && n=$a; p=$a; done; [ -n "$n" ] && [ "$n" != ___ ] && echo "$n" >> "$NOTE"\n[ -n "$n" ] && [ -x "$AVANT" ] && "$AVANT" "$n"\n"$@"; r=$?\n[ -n "$n" ] && [ -x "$APRES" ] && "$APRES" "$n"\nexit $r\n'); os.chmod(s.dir+"/enrobe",0o755); s.a=s.dir+"/a"; projet(s.a); time.sleep(0.03)
    def sh(s,c,d=None): r=subprocess.run(c,shell=True,cwd=d or s.a,env=s.env,capture_output=True,text=True); assert r.returncode==0,(c,r.stderr[-1500:]); return r.stdout
    def lance(s,d,cible,cargo=CARGO,**e):
        open(s.dir+"/note","w").close(); r=subprocess.run([cargo,*s.q,"-v"],cwd=d,env={**s.env,"CARGO_TARGET_DIR":cible,**e},capture_output=True,text=True)
        if r.returncode: raise Faux("le build échoue : "+r.stderr[-1500:])
        s.raisons=[l.strip() for l in r.stderr.splitlines() if l.strip().startswith("Dirty")]; return sorted(open(s.dir+"/note").read().split())
    def sortie(s,cible): return subprocess.run([f"{cible}/{s.p}/prog"],capture_output=True,text=True,env=s.env).stdout
    def fait(s,quoi,d=None,cible=None,plus=None,juste=True,cargo=CARGO,**e):
        """un build ; plus : ce qui peut être relancé au plus (rien : [])"""
        d=d or s.a; cible=cible or s.a+"/target"; n=s.lance(d,cible,cargo,**e); s.journal.append(f"{quoi}: {' '.join(n) or 'rien'}")
        if juste:
            s.n+=1; f=f"{s.dir}/froid{s.n}"; s.lance(d,f,**{**e,"CARGO_SEMIS":"0","AVANT":"","APRES":""}); x,y=s.sortie(cible),s.sortie(f); shutil.rmtree(f)
            if x!=y: raise Faux(f"{quoi} : PROGRAMME PÉRIMÉ\n      obtenu {x!r}\n      juste  {y!r}\n      relancé : {n}")
        if plus is not None and set(n)-set(plus): raise Faux(f"{quoi} : refait pour rien {sorted(set(n)-set(plus))} ; {s.raisons}")
        return n
    def vieux(s,p,t,date=1_600_000_000):
        """comme cp -a : un autre contenu, une vieille date"""
        ecrit(p,t); os.utime(p,(date,date))
CAS={}
def cas(f): CAS[f.__name__]=f; return f
FICHIERS={"module":("bas/src/interne.rs","pub const V: u32 = 101;\n"),"include_str":("bas/src/texte.txt","texte-b\n"),"include_bytes":("bas/src/octets.bin",b"\xff\xfe\x01\x03"),"module_dehors":("commun/partage.rs","pub const P: u32 = 301;\n"),"texte_dehors":("commun/texte.txt","commun-b\n"),"script_fichier":("prog/donnees.txt","donnees-b\n"),"script_dossier":("prog/dossier/un.txt","un-b\n"),"script_sans_rien_dire":("auto/lu.txt","auto-b\n"),"script_lui_meme":("prog/build.rs",None)}
def modifie(s,nom,d=None):
    p,t=FICHIERS[nom]; p=(d or s.a)+"/"+p
    return p,(t if t is not None else open(p).read().replace('"{} {}", fs','"{} ! {}", fs'))
for nom in FICHIERS:
    def f(s,nom=nom):
        s.fait("froid"); s.fait("rien",plus=[]); p,t=modifie(s,nom); avant=open(p,"rb").read(); s.vieux(p,t); s.fait("remplacé, vieille date"); s.fait("rien",plus=[]); ecrit(p,t[::1] if isinstance(t,bytes) else t); s.fait("même contenu, date neuve",plus=None if "script" in nom else []); ecrit(p,avant); s.fait("contenu d'avant"); s.fait("rien",plus=[])
    CAS["vieux_"+nom]=f
    def g(s,nom=nom):
        # en place, même taille, même date, même inode : seul le ctime change
        s.fait("froid"); time.sleep(2.1); s.fait("rien",plus=[]); p,t=modifie(s,nom); t=t if isinstance(t,bytes) else t.encode(); st=os.stat(p)
        if len(t)!=st.st_size: return
        with open(p,"r+b") as x: x.write(t)
        os.utime(p,ns=(st.st_atime_ns,st.st_mtime_ns)); assert os.stat(p).st_ino==st.st_ino and os.stat(p).st_mtime_ns==st.st_mtime_ns; s.fait("même taille, même date, même inode",juste="script" not in nom)
    CAS["ctime_"+nom]=g
@cas
def dates_changees(s):
    s.fait("froid"); 
    for _ in range(2): time.sleep(0.05); s.sh("find . -name '*.rs' -not -name build.rs -not -path './target/*' -exec touch {} + ; touch bas/src/texte.txt bas/src/octets.bin commun/texte.txt"); s.fait("dates des sources",plus=["script:auto","auto","prog"])
    time.sleep(2.1); s.fait("rien",plus=[]); s.fait("rien",plus=[])
@cas
def futur(s):
    for p in("bas/src/interne.rs","commun/partage.rs"): os.utime(s.a+"/"+p,(time.time()+86400,)*2)
    s.fait("froid"); s.fait("2e",juste=False); s.fait("3e : date du futur",plus=[]); ecrit(s.a+"/bas/src/interne.rs","pub const V: u32 = 102;\n"); s.fait("modifié, date plus ancienne")
@cas
def deux_copies(s):
    b=s.dir+"/b"; projet(b); c=s.dir+"/cible"
    for d in(s.a,b): s.sh("find . -type f -exec touch -d 2020-01-01 {} +",d)
    for k,(p,t) in list(FICHIERS.items())[:-1]: s.vieux(b+"/"+p,t,1_577_833_200)
    for i in range(2): s.fait(f"a{i}",s.a,c); s.fait(f"b{i}",b,c); s.fait(f"b{i} encore",b,c,plus=[])
@cas
def hors_de_l_espace(s):
    """l'espace de travail est un sous-dossier, et le code lit des fichiers du dépôt qui n'y sont pas, par un chemin relatif ou par CARGO_MANIFEST_DIR"""
    c=s.dir+"/cible"; D=[]
    for n,git in(("x",0),("y",0),("z",1),("t",1)):
        d=f"{s.dir}/{n}"; D.append((n,d+"/serveur")); ecrit(d+"/serveur/Cargo.toml",'[workspace]\nmembers = ["prog"]\n'); ecrit(d+"/serveur/prog/Cargo.toml",'[package]\nname = "prog"\nversion = "0.1.0"\nedition = "2021"\n')
        ecrit(d+"/serveur/prog/src/main.rs",'fn main() { println!("{} {}", include_str!("../../../api/un.txt"), include_str!(concat!(env!("CARGO_MANIFEST_DIR"), "/../../api/deux.txt"))); }\n')
        for f in("un","deux"): s.vieux(f"{d}/api/{f}.txt",f"{f}-{n}")
        if git: s.sh("git init -q .",d)
        for p in("serveur/Cargo.toml","serveur/prog/Cargo.toml","serveur/prog/src/main.rs"): os.utime(f"{d}/{p}",(1.6e9,)*2)
    for _ in range(2):
        # sans git et par un chemin absolu, rien ne dit que l'autre copie a le sien
        for n,d in D[2:]: s.fait(n,d,c); s.fait(n+" encore",d,c,plus=[])
    for n,d in D[:2]:
        m=d+"/prog/src/main.rs"; t=open(m).read().replace('include_str!(concat!(env!("CARGO_MANIFEST_DIR"), "/../../api/deux.txt"))','include_str!("../../../api/deux.txt")'); s.vieux(m,t)
    for _ in range(2):
        for n,d in D[:2]: s.fait(n,d,c+"2"); s.fait(n+" encore",d,c+"2",plus=[])
@cas
def git_archive(s):
    s.sh("git init -q . && git add -A && git commit -qm 1"); [ecrit(s.a+"/"+p,t) for p,t in list(FICHIERS.values())[:-1]]; s.sh("git commit -qam 2"); c=s.dir+"/cible"
    for n,r in(("v1","HEAD~1"),("v2","HEAD")): os.makedirs(f"{s.dir}/{n}"); s.sh(f"git archive {r} | tar -x -C {s.dir}/{n}")
    for n in("v1","v2","v1","v2"): s.fait(n,f"{s.dir}/{n}",c)
@cas
def rsync_et_cp(s):
    b=s.dir+"/b"; shutil.copytree(s.a,b); [s.vieux(b+"/"+p,t) for p,t in list(FICHIERS.values())[:-1]]; s.fait("froid"); s.sh(f"cp -a {s.a} {s.dir}/orig && rm -rf {s.dir}/orig/target"); s.sh(f"cp -a {b}/. {s.a}/"); s.fait("cp -a d'une autre version"); s.sh(f"cp -a {s.dir}/orig/. {s.a}/"); s.fait("cp -a de la première")
    if shutil.which("rsync"): s.sh(f"rsync -a {b}/ {s.a}/"); s.fait("rsync -a"); s.sh(f"rsync -a --inplace {s.dir}/orig/ {s.a}/"); s.fait("rsync -a --inplace")
@cas
def branches(s):
    s.sh("git init -q -b un . && git add -A && git commit -qm 1 && git checkout -qb deux"); ecrit(*[s.a+"/"+FICHIERS["module"][0],FICHIERS["module"][1]]); s.sh("git commit -qam 2"); s.fait("deux"); s.sh("git checkout -q un"); s.fait("un"); s.sh("git checkout -q deux"); s.sh("git checkout -q un"); s.fait("aller-retour sans build",plus=[]); s.sh("git checkout -q deux"); s.fait("deux")
    w=s.dir+"/wt"; s.sh(f"git worktree add -q --detach {w} un"); s.fait("worktree neuf",w,w+"/target"); s.fait("rien",w,w+"/target",plus=[]); s.fait("worktree, cible commune",w); s.fait("principal, cible commune")
@cas
def effaces_et_ajoutes(s):
    s.fait("froid"); d=s.a+"/prog/dossier"; t0=os.stat(d); s.vieux(d+"/trois.txt","trois\n"); os.utime(d,ns=(t0.st_atime_ns,t0.st_mtime_ns)); s.fait("fichier ajouté, vieilles dates"); os.remove(d+"/trois.txt"); os.utime(d,ns=(t0.st_atime_ns,t0.st_mtime_ns)); s.fait("effacé, vieille date"); s.fait("rien",plus=[])
    os.rename(d+"/un.txt",d+"/autre.txt"); os.utime(d,ns=(t0.st_atime_ns,t0.st_mtime_ns)); s.fait("renommé, vieille date"); p=s.a+"/bas/src/interne.rs"; t=open(p).read(); os.remove(p)
    try: s.lance(s.a,s.a+"/target"); raise Faux("un fichier effacé passe pour inchangé")
    except Faux as e:
        if "échoue" not in str(e): raise
    ecrit(p,t); s.fait("fichier revenu")
@cas
def pendant(s):
    """un fichier enregistré pendant la compilation : avant que rustc lise, après, avec une date neuve ou vieille"""
    for i,(quand,nom,vieux) in enumerate([(q,n,v) for q in("AVANT","APRES") for n in("module","include_str","include_bytes","module_dehors") for v in(0,1)]):
        p,t=modifie(s,nom); crate="prog" if "dehors" in nom else "bas"; orig=open(p,"rb").read(); nv=(t if isinstance(t,bytes) else t.encode()); nv=nv if nv!=orig else nv; ecrit(s.dir+"/nv",nv); x=s.dir+"/change"
        ecrit(x,f'#!/bin/sh\n[ "$1" = {crate} ] || exit 0\ncat {s.dir}/nv > {p}\n'+(f"touch -d 2020-01-01 {p}\n" if vieux else "")); os.chmod(x,0o755)
        q=s.a+"/bas/src/lib.rs" if crate=="bas" else s.a+"/prog/src/main.rs"; open(q,"a").write(f"// {i}\n"); s.fait(f"{quand} {nom} {'vieux' if vieux else 'neuf'}",juste=False,**{quand:x}); s.fait("  ensuite"); s.fait("  rien",plus=[]); ecrit(p,orig); s.fait("  remis")
@cas
def scripts_pendant(s):
    x=s.dir+"/change"; p=s.a+"/prog/donnees.txt"; s.fait("froid"); b=s.a+"/prog/build.rs"; t=open(b).read(); open(b,"w").write(t.replace('    fs::write(format!("{}/genere.rs"','    if let Ok(x) = std::env::var("CHANGE") { std::process::Command::new(x).status().unwrap(); }\n    fs::write(format!("{}/genere.rs"',1)); ecrit(x,f"#!/bin/sh\necho pendant > {p}\ntouch -d 2020-01-01 {p}\n"); os.chmod(x,0o755); s.fait("remplacé pendant que le script tourne",juste=False,CHANGE=x); s.fait("ensuite"); s.fait("rien",plus=[])
@cas
def variable(s): s.fait("froid"); s.fait("posée",ESSAI_VAR="1"); s.fait("pareille",plus=[],ESSAI_VAR="1"); s.fait("changée",ESSAI_VAR="2"); s.fait("enlevée")
@cas
def deplace(s): s.fait("froid",cible=s.a+"/target"); n=s.dir+"/ailleurs"; os.rename(s.a,n); s.fait("dossier renommé",n,n+"/target",plus=["prog"]); s.fait("rien",n,n+"/target",plus=[])
@cas
def ancien(s):
    if not o.ancien: return
    s.fait("ancien",cargo=o.ancien); s.fait("nouveau après l'ancien",plus=["prog"]); s.fait("rien",plus=[]); s.fait("ancien après le nouveau",cargo=o.ancien,juste=False,plus=["prog"]); p,t=modifie(s,"module"); ecrit(p,t); s.fait("modifié, ancien",cargo=o.ancien); time.sleep(2.1); s.fait("vu par le nouveau",plus=[]); s.vieux(p,"pub const V: u32 = 107;\n"); s.fait("remplacé, nouveau")
@cas
def interrompu(s):
    s.fait("froid"); [open(f"{r}/{f}.123","w").write("moitié") for r,_,fs in os.walk(s.a+"/target") for f in fs if f.startswith("dep-")]; time.sleep(0.05); s.sh("touch bas/src/interne.rs"); time.sleep(2.1); s.fait("reste d'un arrêt",plus=[])
    for r,_,fs in os.walk(s.a+"/target"):
        for f in fs:
            if f.startswith("dep-") and not f.endswith(".123"): p=f"{r}/{f}"; b=open(p,"rb").read(); st=os.stat(p); i=b.find(b"stats-1"); open(p,"wb").write(b[:i+20] if i>0 else b); os.utime(p,ns=(st.st_atime_ns,st.st_mtime_ns))
    s.fait("fin coupée"); s.fait("rien",plus=[])  # personne ne sait plus ce que les macros ont vu : la date compte, une fois
def un(x):
    nom,r,se=x; t=time.time()
    try: s=Cas(nom,r,se); CAS[nom](s); e=None
    except Faux as f: e=str(f)
    except Exception: e=traceback.format_exc()[-1800:]
    if not o.garde: shutil.rmtree(s.dir,ignore_errors=True)
    return f"{nom} {'--release' if r else 'build'} {'semis' if se else 'sans semis'}",e,s.journal,time.time()-t
L=[(n,r,se) for n in CAS if re.search(o.k,n) for r in(False,True) for se in(True,False)]; rates=0
with cf.ThreadPoolExecutor(o.j) as ex:
    for nom,e,j,t in ex.map(un,L):
        if e: rates+=1; print(f"RATÉ {nom} ({t:.0f} s)\n   {e}\n   suite : {' | '.join(j)}",flush=True)
print(f"{len(L)} cas, {rates} ratés"); 
if not o.garde: shutil.rmtree(BASE,ignore_errors=True)
sys.exit(bool(rates))
