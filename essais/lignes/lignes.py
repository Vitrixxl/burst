"""lignes.py <chaîne> : une ligne ajoutée dans la première fonction ; combien des 20 suivantes sont vérifiées à nouveau, selon ce qu'elles contiennent ?
Il faut l'outil `summarize` de measureme dans ~/.cache/rustc-rapide."""
import subprocess, os, json, glob, shutil, sys, tempfile, concurrent.futures as cf
R=os.path.expanduser("~/.cache/rustc-rapide"); tc=sys.argv[1]; S=tempfile.mkdtemp(prefix="lignes-")
corps={"let":"let a = x; a","let typé":"let a: u64 = x; a","binaire":"x * 3 + 1","appel":"std::cmp::max(x, 2)","méthode":"x.wrapping_add(4)","champ":"(x, 1u8).0","if":"if x > 2 { x } else { 4 }","match":"match x { 1 => 2, n if n > 4 => 5, _ => x }","fermeture":"(|y: u64| y + 1)(x)","while":"while x > 9 {} x","for":"for _ in 0..x {} x","question":'"3".parse::<u64>().ok()?; Some(x)',"async bloc":"let _ = async { 1u8 }; x","await":"let _ = async { std::future::ready(1u8).await }; x","println":'println!("{x}"); x',"matches":"matches!(x, 1 | 2) as u64","index":"[1u64, 2][x as usize]","ref":"*(&x)","return":"return x;","bloc":"{ x }","let else":"let Some(y) = Some(x) else { return 1 }; y","if let":"if let Some(y) = Some(x) { y } else { 2 }","macro locale":"ajoute!(x, 1)","chaîne":'"abc".len() as u64',"derive":"#[derive(Debug, Clone, PartialEq, Default)] struct Q { a: u64 } let q = Q { a: x }; q.clone().a","struct":"P { a: x }.a","unsafe":"unsafe { *(&raw const x) }"}
def src(c, n, plus):
    ret="Option<u64>" if c=="question" else "u64"
    return "macro_rules! ajoute { ($a:expr, $b:expr) => { $a + $b } }\npub struct P { a: u64 }\npub fn tete() -> u64 {\n"+("    std::hint::black_box(1u64);\n" if plus else "")+"    7\n}\n"+"".join(f"pub fn f{i}(x: u64) -> {ret} {{ {corps[c]} }}\n" for i in range(n))
def un(c):
    d=f"{S}/{tc}-{list(corps).index(c)}"; shutil.rmtree(d,ignore_errors=True); os.makedirs(d); r=[]
    for k,plus in enumerate((0,1)):
        open(d+"/lib.rs","w").write(src(c,20,plus)); p=f"{d}/p{k}"; os.makedirs(p)
        q=subprocess.run([f"{R}/tc/{tc}/bin/rustc","--edition=2024","--crate-type=lib","-Cdebuginfo=2","-Cembed-bitcode=no",f"-Cincremental={d}/inc","lib.rs",f"-Zself-profile={p}"],cwd=d,env={**os.environ,"RUSTC_BOOTSTRAP":"1"},capture_output=True,text=True)
        assert q.returncode==0,q.stderr
        f=glob.glob(p+"/*.mm_profdata")[0][:-12]; subprocess.run([R+"/summarize","summarize","--json",f],check=True,capture_output=True,cwd=p)
        j=json.load(open(glob.glob(p+"/*.json")[0])); r.append({x["label"]:x["invocation_count"] for x in j["query_data"]})
    return c,r
with cf.ThreadPoolExecutor(8) as e:
    print(f"{'20 fonctions après la ligne ajoutée':36} typeck  borrowck  optimized_mir  codegen fn")
    for c,(a,b) in e.map(un,corps): print(f"{c:36} {b.get('typeck_root',0):6} {b.get('mir_borrowck',0):9} {b.get('optimized_mir',0):14} {b.get('codegen fn',0):11}")
shutil.rmtree(S)
