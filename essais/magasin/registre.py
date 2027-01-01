"""Un registre local plein de crates piégées, et des projets qui s'en servent."""
import hashlib, io, json, os, tarfile

# nom -> (version, dépendances {nom: features}, [build], options du manifeste, fichiers, features)
MACROS = '''
use proc_macro::TokenStream;
#[proc_macro] pub fn trois(_: TokenStream) -> TokenStream { "3u32".parse().unwrap() }
#[proc_macro_derive(Nom)] pub fn nom(t: TokenStream) -> TokenStream {
    let mut it = t.into_iter(); while it.next().unwrap().to_string() != "struct" {} let n = it.next().unwrap();
    format!("impl {n} {{ pub fn nom() -> &'static str {{ \\"{n}\\" }} }}").parse().unwrap() }
'''
CRATES = {
  # une bibliothèque toute simple, avec une fonctionnalité, une panique et du générique
  "feuille": dict(features={"plus": []}, src='''
    pub fn valeur() -> u32 { if cfg!(feature = "plus") { 11 } else { 10 } }
    pub fn panique() { panic!("aie") } fn jamais() {}
    #[inline(never)] pub fn double<T: std::ops::Add<Output = T> + Copy>(t: T) -> T { t + t }'''),
  "macros": dict(proc=True, src=MACROS),
  # une macro qui lit l'environnement, une crate qui s'en sert, et une autre qui la réexporte sans rien dire
  "macro_env": dict(proc=True, src='''use proc_macro::TokenStream;
#[proc_macro] pub fn lue(_: TokenStream) -> TokenStream { format!("{:?}", std::env::var("VAR_MACRO").unwrap_or("rien".into())).parse().unwrap() }'''),
  "relais": dict(deps={"macro_env": []}, src='pub use macro_env::lue;'),
  "cliente": dict(deps={"relais": []}, src='pub const V: &str = relais::lue!();'),
  # ne dit rien de ce qu'elle regarde : ni rerun-if-changed, ni rerun-if-env-changed
  "muette": dict(build='''fn main() { let d = std::env::var("OUT_DIR").unwrap();
    let v = std::env::var("VAR_MUETTE").unwrap_or("rien".into());
    std::fs::write(d + "/g.rs", format!("pub const V: &str = {v:?};")).unwrap(); }''',
    src='include!(concat!(env!("OUT_DIR"), "/g.rs"));'),
  "bavarde": dict(build='''fn main() { println!("cargo:rerun-if-env-changed=VAR_DITE"); println!("cargo:rerun-if-env-changed=CARGO_PKG_NAME"); println!("cargo:rerun-if-env-changed=OUT_DIR");
    println!("cargo:rustc-env=CUITE={}", std::env::var("VAR_DITE").unwrap_or("absente".into())); }''',
    src='pub const V: &str = env!("CUITE");'),
  "liseuse": dict(src='pub const V: Option<&str> = option_env!("VAR_LUE");'),
  # dépend d'un fichier hors du paquet
  "dehors": dict(build='''fn main() { println!("cargo:rerun-if-env-changed=CHEMIN_DEHORS"); let Ok(p) = std::env::var("CHEMIN_DEHORS") else { println!("cargo:rustc-env=DEHORS=sans"); return };
    println!("cargo:rerun-if-changed={p}"); println!("cargo:rustc-env=DEHORS={}", std::fs::read_to_string(&p).unwrap_or("illisible".into()).trim()); }''',
    src='pub const V: &str = env!("DEHORS");'),
  # dépend de tout un dossier hors du paquet : noms, contenus, dossiers vides
  "dossiere": dict(build='''fn liste(d: &std::path::Path, n: &str, v: &mut Vec<String>) { for e in std::fs::read_dir(d).unwrap() { let p = e.unwrap().path(); let n = format!("{n}{}", p.file_name().unwrap().to_str().unwrap()); if p.is_dir() { v.push(format!("{n}/")); liste(&p, &format!("{n}/"), v) } else { v.push(format!("{n}={}", std::fs::read_to_string(&p).unwrap())) } } }
    fn main() { println!("cargo:rerun-if-env-changed=CHEMIN_DOSSIER"); let p = std::env::var("CHEMIN_DOSSIER").unwrap(); println!("cargo:rerun-if-changed={p}"); let mut v = vec![]; liste(p.as_ref(), "", &mut v); v.sort(); println!("cargo:rustc-env=D={}", v.join(",")); }''',
    src='pub const V: &str = env!("D");'),
  # copie un fichier à côté du programme, comme ort ou sdl2
  "evadee": dict(build='''fn main() { println!("cargo:rerun-if-changed=build.rs"); let o = std::path::PathBuf::from(std::env::var("OUT_DIR").unwrap());
    std::fs::write(o.ancestors().nth(4).unwrap().join("evadee.txt"), "bien").unwrap(); }''',
    src='''pub fn v() -> String { let e = std::env::current_exe().unwrap(); std::fs::read_to_string(e.parent().unwrap().join("evadee.txt")).unwrap_or("PERDU".into()) }'''),
  # échoue sans une variable que le magasin cache
  "exigeante": dict(build='''fn main() { println!("cargo:rerun-if-changed=build.rs"); println!("cargo:rustc-env=T={}", std::env::var("TERM").expect("il faut TERM")); }''',
    src='pub const V: &str = env!("T");'),
  # déclare une variable que le magasin cache
  "curieuse": dict(build='''fn main() { println!("cargo:rerun-if-env-changed=COLORTERM"); println!("cargo:rustc-env=C={}", std::env::var("COLORTERM").unwrap_or("aucune".into())); }''',
    src='pub const V: &str = env!("C");'),
  "native": dict(links="native", build='''use std::process::Command;
    fn main() { println!("cargo:rerun-if-changed=n.c"); let o = std::env::var("OUT_DIR").unwrap();
      assert!(Command::new("cc").args(["-g", "-c", "n.c", "-o"]).arg(format!("{o}/n.o")).status().unwrap().success());
      assert!(Command::new("ar").args(["crsD", &format!("{o}/libnat.a"), &format!("{o}/n.o")]).status().unwrap().success());
      println!("cargo:rustc-link-search=native={o}"); println!("cargo:rustc-link-lib=static=nat"); println!("cargo:dossier={o}"); println!("cargo:nombre=7"); }''',
    files={"n.c": "int nat(int x) { return x * 7; }\n"}, src='unsafe extern "C" { fn nat(x: i32) -> i32; } pub fn v() -> i32 { unsafe { nat(6) } }'),
  # lit ce que native lui transmet
  "native2": dict(deps={"native": []}, build='''fn main() { println!("cargo:rerun-if-changed=build.rs"); println!("cargo:rustc-env=N={}", std::env::var("DEP_NATIVE_NOMBRE").unwrap());
      assert!(std::path::Path::new(&std::env::var("DEP_NATIVE_DOSSIER").unwrap()).join("libnat.a").exists()); }''',
    src='pub fn v() -> String { format!("{} {}", env!("N"), native::v()) }'),
  # deux macros qui cherchent le projet, comme toml-cfg : depuis --out-dir, ou par PWD ; et les bibliothèques qui s'en servent
  "boussole": dict(proc=True, src='''use proc_macro::TokenStream; use std::path::PathBuf;
    fn lis(mut d: PathBuf) -> TokenStream { loop { if let Ok(t) = std::fs::read_to_string(d.join("reglage.txt")) { return format!("{:?}", t.trim()).parse().unwrap() } if !d.pop() { return "\\"defaut\\"".parse().unwrap() } } }
    #[proc_macro] pub fn par_out_dir(_: TokenStream) -> TokenStream { let a: Vec<String> = std::env::args().collect(); lis(a[a.iter().position(|x| x == "--out-dir").unwrap() + 1].clone().into()) }'''),
  "boussole_pwd": dict(proc=True, src='''use proc_macro::TokenStream;
    #[proc_macro] pub fn par_pwd(_: TokenStream) -> TokenStream { let f = std::env::var("PWD").unwrap_or_default() + "/reglage.txt"; if std::path::Path::new(&f).exists() { format!("include_str!({f:?})").parse().unwrap() } else { "\\"defaut\\"".parse().unwrap() } }'''),
  "reglee": dict(deps={"boussole": []}, src='pub const V: &str = boussole::par_out_dir!();'),
  "reglee_pwd": dict(deps={"boussole_pwd": []}, src='pub const V: &str = boussole_pwd::par_pwd!();'),
  # deux scripts qui cherchent le projet et se rabattent en silence : en remontant depuis OUT_DIR, ou par PWD
  "fouineuse": dict(build='''fn main() { println!("cargo:rerun-if-changed=build.rs"); let mut d = std::path::PathBuf::from(std::env::var("OUT_DIR").unwrap());
    let v = loop { if let Ok(t) = std::fs::read_to_string(d.join("reglage.txt")) { break t } if !d.pop() { break "defaut".into() } }; println!("cargo:rustc-env=R={}", v.trim()); }''', src='pub const V: &str = env!("R");'),
  "fouineuse_pwd": dict(build='''fn main() { println!("cargo:rerun-if-changed=build.rs"); let v = std::fs::read_to_string(std::env::var("PWD").unwrap_or("/nulle/part".into()) + "/reglage.txt").unwrap_or("defaut".into()); println!("cargo:rustc-env=R={}", v.trim()); }''', src='pub const V: &str = env!("R");'),
  # une macro et un script liés à une bibliothèque du système
  "zmacro": dict(proc=True, src='''use proc_macro::TokenStream; #[link(name = "z")] unsafe extern "C" { fn zlibVersion() -> *const u8; }
    #[proc_macro] pub fn z(_: TokenStream) -> TokenStream { let p = unsafe { zlibVersion() }; format!("{}u32", (!p.is_null()) as u32).parse().unwrap() }'''),
  "zscript": dict(deps={"zmacro": []}, build='''#[link(name = "z")] unsafe extern "C" { fn zlibVersion() -> *const u8; }
    fn main() { println!("cargo:rerun-if-changed=build.rs"); println!("cargo:rustc-env=Z={}", unsafe { !zlibVersion().is_null() }); }''', src='pub const V: &str = env!("Z"); pub const M: u32 = zmacro::z!();'),
  # se passe d'un outil tant qu'il n'est pas installé
  "bricoleuse": dict(build='''fn main() { println!("cargo:rerun-if-changed=build.rs"); let o = std::process::Command::new("outil-rare").output().map(|o| String::from_utf8(o.stdout).unwrap()).unwrap_or("sans outil".into()); println!("cargo:rustc-env=O={}", o.trim()); }''', src='pub const V: &str = env!("O");'),
  # regarde le système, et contient de quoi chercher le projet
  "mixte": dict(build='''fn main() { println!("cargo:rerun-if-changed=build.rs"); let c = std::path::Path::new("Cargo.toml").exists(); println!("cargo:rustc-env=M={c} {:?}", std::env::var("VAR_MIXTE").ok()); }''', src='pub const V: &str = env!("M");'),
  # ne donne jamais deux fois la même chose
  "instable": dict(build='''fn main() { println!("cargo:rustc-env=H={:?}", std::time::SystemTime::now()); }''', src='pub const V: &str = env!("H");'),
  # lit un fichier du dehors, puis prend son temps
  "lente": dict(build='''fn main() { println!("cargo:rerun-if-env-changed=CHEMIN_LENT"); let p = std::env::var("CHEMIN_LENT").unwrap(); println!("cargo:rerun-if-changed={p}"); let t = std::fs::read_to_string(&p).unwrap();
    std::fs::write(p + ".lu", "").unwrap(); std::thread::sleep(std::time::Duration::from_millis(1500)); println!("cargo:rustc-env=L={}", t.trim()); }''', src='pub const V: &str = env!("L");'),
  # échoue dans le magasin, sans qu'on puisse voir quelle variable il lui faut
  "exigeante2": dict(build='''fn main() { println!("cargo:rerun-if-changed=build.rs"); std::thread::sleep(std::time::Duration::from_millis(700)); let n = ["CLAUDE_", "X_", "ESSAI"].concat(); println!("cargo:rustc-env=T={}", std::env::var(&n).expect("il faut la variable")); }''', src='pub const V: &str = env!("T");'),
  # un programme, pour cargo install
  "outil": dict(deps={"haute": [], "native2": []}, src="", files={"src/main.rs": 'fn main() { println!("{} {}", haute::v(), native2::v()); }'}),
  "haute": dict(deps={"feuille": [], "macros": [], "muette": [], "bavarde": [], "liseuse": []}, src='''
    #[derive(macros::Nom)] pub struct Truc;
    pub fn v() -> String { format!("{} {} {} {} {:?} {}", feuille::double(feuille::valeur()), macros::trois!(), muette::V, bavarde::V, liseuse::V, Truc::nom()) }'''),
}

def manifeste(nom, c):
    m = f'[package]\nname = "{nom}"\nversion = "1.0.0"\nedition = "2024"\n'
    if "links" in c: m += f'links = "{c["links"]}"\n'
    if c.get("proc"): m += "[lib]\nproc-macro = true\n"
    m += "[features]\n" + "".join(f"{k} = {json.dumps(v)}\n" for k, v in c.get("features", {}).items())
    return m + "[dependencies]\n" + "".join(f'{d} = {{ version = "1", features = {json.dumps(f)} }}\n' for d, f in c.get("deps", {}).items())

def registre(racine):
    """Écrit le registre dans `racine`, comme `cargo local-registry`."""
    for nom, c in CRATES.items():
        fichiers = {"Cargo.toml": manifeste(nom, c), "src/lib.rs": c["src"], **c.get("files", {})}
        if "build" in c: fichiers["build.rs"] = c["build"]
        b = io.BytesIO()
        with tarfile.open(fileobj=b, mode="w:gz") as t:
            for f, texte in sorted(fichiers.items()):
                i = tarfile.TarInfo(f"{nom}-1.0.0/{f}"); i.size = len(texte.encode()); i.mtime = 1_700_000_000; t.addfile(i, io.BytesIO(texte.encode()))
        os.makedirs(racine, exist_ok=True); open(f"{racine}/{nom}-1.0.0.crate", "wb").write(b.getvalue())
        ligne = dict(name=nom, vers="1.0.0", cksum=hashlib.sha256(b.getvalue()).hexdigest(), features=c.get("features", {}), yanked=False, links=c.get("links"),
          deps=[dict(name=d, req="^1", features=f, optional=False, default_features=True, target=None, kind="normal") for d, f in c.get("deps", {}).items()])
        d = f"{racine}/index/{nom[:2]}/{nom[2:4]}"; os.makedirs(d, exist_ok=True); open(f"{d}/{nom}", "w").write(json.dumps(ligne) + "\n")

def projet(dossier, deps, corps, extra="", config=""):
    """Un projet : `deps` {nom: features}, `corps` le contenu de main."""
    os.makedirs(f"{dossier}/src", exist_ok=True); n = os.path.basename(dossier)
    open(f"{dossier}/Cargo.toml", "w").write(f'[package]\nname = "{n}"\nversion = "0.1.0"\nedition = "2024"\n[workspace]\n[dependencies]\n'
      + "".join(f'{d} = {{ version = "1", features = {json.dumps(f)} }}\n' for d, f in deps.items()) + extra)
    open(f"{dossier}/src/main.rs", "w").write("fn main() {\n" + corps + "\n}\n")
    if config: os.makedirs(f"{dossier}/.cargo", exist_ok=True); open(f"{dossier}/.cargo/config.toml", "w").write(config)
