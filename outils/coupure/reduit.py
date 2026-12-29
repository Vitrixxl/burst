import os, subprocess, sys, shutil
R=os.path.expanduser("~/.cache/rustc-rapide"); sys.path.insert(0,R); from iface import lit
B=f"{R}/tc/{sys.argv[1]}/bin/rustc"; D="/tmp/reduit"; shutil.rmtree(D,ignore_errors=True); os.makedirs(D); os.chdir(D)
def h(src,n="x"):
    open("s.rs","w").write(src)
    p=subprocess.run([B,"--edition","2024","--crate-name","m","--crate-type","lib","--emit=metadata,link","-Cdebuginfo=2","-Cmetadata=x","--cap-lints","allow","--out-dir",n,"s.rs"],env=dict(os.environ,RUSTC_INTERFACE_USES=D+"/u"),capture_output=True,text=True)
    if p.returncode: return "ERREUR "+p.stderr[:300]
    return lit(n+"/libm.rmeta")["iface"]
def t(nom,a,b):
    x,y=h(a),h(b); print(f"{nom:52} {'=' if x==y else '≠'} {x if x.startswith('ERR') else ''}{y if y.startswith('ERR') else ''}")
C="mod i { pub fn j() -> usize { 0 } %s }\n%s"
f=lambda s:s.replace("{ 0 }","{ (|| 0)() }",1)
suites={"rien":"","fn publique":"pub fn q() -> usize { i::j() }","generique":"pub fn g<T: Clone>(x: &T) -> T { x.clone() }",
"impl Trait":"pub fn s() -> impl Iterator<Item=i32> { (0..4).map(|x| x * 3) }","async":"pub async fn a(x: i32) -> i32 { x }",
"async qui attend":"pub async fn a(x: i32) -> i32 { std::future::ready(x).await }\nasync fn b() {}","async privée":"async fn b() {}\npub fn z() {}","async deux":"pub async fn a(x: i32) -> i32 { b(x).await }\nasync fn b(x: i32) -> i32 { std::future::ready(x).await }",
"statique paresseuse":"pub static P: std::sync::LazyLock<String> = std::sync::LazyLock::new(|| \"a\".to_string());",
"derive Debug":"#[derive(Debug)] pub struct B { a: u8 }","derive PartialEq":"#[derive(PartialEq)] pub struct B { a: u8 }","derive Default":"#[derive(Default)] pub struct B { a: u8 }","derive Clone":"#[derive(Clone)] pub struct B { a: u8 }",
"macro exportée":"#[macro_export] macro_rules! d { ($e:expr) => { $e * 2 } }","cfg":"#[cfg(feature=\"g\")] pub fn e() {}","trait":"pub trait F { const C: usize = 0; fn n(&self) -> String { \"f\".to_string() } }","fermeture générique":"pub fn g<T: Copy + Into<i64>>(v: &[T]) -> i64 { v.iter().map(|x| (*x).into() * 2).sum() }","fermeture privée":"fn g() -> i32 { (|| 1)() }\npub fn h() -> i32 { g() }"}
for n,s in suites.items(): t("fermeture + "+n, C%("",s), f(C%("",s)))
b="pub mod m { pub fn a() {} }\n"
t("use privé", b, "use std::fmt::Debug;\n"+b); t("use privé après un use", "use std::fmt; "+b, "use std::fmt; use std::io; "+b)
t("méthode privée","pub struct S; impl S { pub fn a(&self) {} }","pub struct S; impl S { pub fn a(&self) {} fn b(&self) {} }")
t("struct dans un corps","fn p() {}\npub fn q() { p() }","fn p() { struct Z(u8); let _ = Z(1); }\npub fn q() { p() }")
t("struct dans un corps, unité","fn p() {}\npub fn q() { p() }","fn p() { struct Z; let _ = Z; }\npub fn q() { p() }")
t("enum dans un corps","fn p() {}\npub fn q() { p() }","fn p() { enum Z { A } let _ = Z::A; }\npub fn q() { p() }")
t("fn dans un corps","fn p() {}\npub fn q() { p() }","fn p() { fn z() {} z() }\npub fn q() { p() }")
