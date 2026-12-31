#!/usr/bin/env python3
"""precoce.py <chaîne> [-j n] [-k filtre] [--reference chaîne] : partir avant ses dépendances ne change rien.
Quatre crates en chaîne (bas ← milieu ← haut ← prog), chacune correcte ou fausse à une étape de la compilation : mêmes messages, même ordre, même code de retour, mêmes fichiers avec et sans CARGO_EARLY_INTERFACES.
Puis : Ctrl-C et kill -9 au milieu et reprise, -j1, --keep-going, JSON. Compte les cas où une crate est vraiment partie en avance."""
import concurrent.futures as cf, hashlib, itertools, os, random, re, shutil, signal, subprocess, sys, tempfile, time
R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); a = sys.argv[1:]; opt = lambda n, d: a[a.index(n) + 1] if n in a else d
C = a[0]; REF = opt("--reference", C); J = int(opt("-j", "3")); K = opt("-k", ""); D = tempfile.mkdtemp(prefix="precoce-", dir=R + "/target")
LENT = "\n".join(f"fn lent{i}(x: u32) -> u32 {{ let v: Vec<u32> = (0..x).map(|y| y * {i}).filter(|z| z % 3 != 0).collect(); let mut s = 0u32; for w in &v {{ s = s.wrapping_add(*w); if s > 1000 {{ s /= 2 }} }} s.max(v.len() as u32) }}" for i in range(500)) + "\npub fn lents() -> u32 { " + " + ".join(f"lent{i}(3)" for i in range(500)) + " }\n"
BAS = '''
#[macro_export] macro_rules! carre { ($x:expr) => { { let y = $x; $crate::mul(y, y) } }; }
#[macro_export] macro_rules! faire { ($n:ident) => { pub fn $n() -> u32 { $crate::interne::secret::<u8>() + $crate::carre!(3u32) } }; }
#[macro_export] macro_rules! structure { ($(#[$m:meta])* $n:ident { $($f:ident : $t:ty),* }) => { $(#[$m])* pub struct $n { $(pub $f: $t),* } impl $crate::Nom for $n { fn nom() -> &'static str { stringify!($n) } } }; }
pub mod interne { #[doc(hidden)] pub fn secret<T>() -> u32 { std::mem::size_of::<T>() as u32 } pub(crate) struct Cachee; pub mod prelude { pub use crate::{Nom, Boite, Boite as Caisse, interne::secret}; pub use crate::Couleur::*; } }
pub fn mul<T: std::ops::Mul<Output = T>>(a: T, b: T) -> T { a * b }
/// Un trait documenté.
pub trait Nom { const LONGUEUR: usize = 3; fn nom() -> &'static str; fn long() -> String { Self::nom().repeat(2) } }
#[derive(Debug, Clone, PartialEq)] pub struct Boite<'a, T: 'a>(pub &'a [T], pub usize);
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash)] pub enum Couleur { Rouge, Vert(u8), Bleu { force: u16 } }
impl<'a, T> Boite<'a, T> { pub const VIDE: usize = 0; #[inline] pub fn premier(&self) -> Option<&'a T> { self.0.first() } pub fn tous(&self) -> impl Iterator<Item = &'a T> + 'a { let s = self.0; s.iter() } }
pub const TAILLE: usize = 4; pub static NOMS: [&str; TAILLE] = ["a", "b", "c", "d"]; pub type Paire<T> = (T, T);
pub async fn plus_tard(x: u32) -> u32 { x + 1 }
#[deprecated(note = "trop vieux")] pub fn vieux() {}
#[cfg(any())] pub mod absent { pub fn rien() {} }
'''
MILIEU = '''
pub use bas::{self, interne::prelude, carre, Paire}; use bas::interne::prelude::*;
bas::faire!(neuf); bas::structure!(#[derive(Debug, Default)] Point { x: i32, y: i32 });
#[macro_export] macro_rules! double { ($x:expr) => { $crate::carre!($x) + $crate::bas::carre!($x) }; }
pub fn boite(x: &[u8]) -> Boite<u8> { Boite(x, bas::TAILLE) } pub struct Suite<const N: usize>(pub [u8; N]); pub fn quatre() -> Suite<{ bas::TAILLE }> { Suite([1; bas::TAILLE]) }
pub fn couleur(c: bas::Couleur) -> u32 { match c { Rouge => 1, Vert(x) => x as u32, Bleu { force } => force as u32 } } pub fn noms() -> String { <Point as Nom>::long() + bas::NOMS[1] }
pub fn futur() -> impl std::future::Future<Output = u32> + Send { async { bas::plus_tard(2).await } } pub trait Fils: Nom { fn double(&self) -> Paire<u32> { (1, 2) } } impl Fils for Point {}
'''
HAUT = '''
use milieu::prelude::*; pub use milieu::bas::Couleur; milieu::bas::structure!(Autre { p: milieu::Point });
pub fn total() -> u32 { milieu::double!(4u32) + milieu::neuf() + milieu::couleur(Bleu { force: 7 }) + milieu::boite(&[1, 2, 3]).tous().map(|x| *x as u32).sum::<u32>() + milieu::quatre().0.len() as u32 + secret::<u64>() }
pub fn textes() -> String { format!("{} {} {:?} {:?}", Autre::long(), milieu::noms(), milieu::Point::default(), Caisse(&[1u8], 2)) } pub fn envoi() { fn e<T: Send>(_: T) {} e(milieu::futur()) }
'''
AIDE = '''
#![no_std]
extern crate alloc; use alloc::{format, string::String, vec, vec::Vec}; #[macro_export] macro_rules! chaine { ($x:expr) => { $crate::texte($x) }; }
pub fn texte(x: u32) -> String { let v: Vec<u32> = vec![x; 2]; format!("{}", v.iter().sum::<u32>() + lents() * 0) }
'''
MAC = '''
use proc_macro::TokenStream; #[proc_macro] pub fn un(_: TokenStream) -> TokenStream { aide::chaine!(21).parse().unwrap() }
#[proc_macro_derive(Compte)] pub fn compte(_: TokenStream) -> TokenStream { format!("pub fn compte() -> &'static str {{ \\"{} {}\\" }}", aide::texte(4), env!("DU_SCRIPT")).parse().unwrap() }
'''
PROG = 'fn main() { println!("{} {} {}", haut::total(), haut::textes(), milieu::bas::vaut()); haut::envoi(); }\n'
E = {  # ce qui change dans la crate @
    "bon": "", "avertit": "pub fn avertit_@() { let inutile_@ = 1; }", "syntaxe": "pub fn syntaxe_@() { let = ; }", "macro": "pub fn macro_@() { inconnue_@!(); }", "macro2": "macro_rules! m_@ { (a) => {} } m_@!(b);",
    "nom": "pub fn nom_@() { absente_@(); }", "import": "use std::absent_@;", "type": "pub fn type_@() -> u32 { \"texte\" }", "signature": "pub fn signature_@(x: Inconnu_@) {}", "bf": "pub struct Bf_@<T: Copy>(T); pub fn bf_@(_: Bf_@<String>) {}",
    "coherence": "pub struct Co_@; impl Clone for Co_@ { fn clone(&self) -> Self { Co_@ } } impl Clone for Co_@ { fn clone(&self) -> Self { Co_@ } }", "emprunt": "pub fn emprunt_@() { let v = vec![1]; drop(v); drop(v); }",
    "constante": "pub const CONSTANTE_@: u8 = 255 + 1;", "lint": "#[deny(unused_variables)] pub fn lint_@() { let refuse_@ = 1; }", "mono": "pub fn mono_@() { struct A<const N: usize>; impl<const N: usize> A<N> { const C: () = assert!(N > 3); } fn f<const N: usize>() { A::<N>::C } f::<2>() }",
    "deux": "pub fn deux1_@() -> u32 { 'a' } pub fn deux2_@() { let v = vec![1]; drop(v); drop(v); }", "opaque": "pub fn opaque_@() -> impl Sized { opaque_@() }", "publique": "mod prive_@ { pub struct P; } fn p_@() -> prive_@::P { prive_@::P } pub fn dead_@() { fn morte_@() {} }",
}
def ecrit(d, v):  # toujours une seule chaîne, sinon l'ordre des messages dépend de la vitesse ; avec aide ou mac dans v : aide (no_std) ← script de mac ← mac ← bas ← …
    plus = "aide" in v or "mac" in v; bas = BAS + "pub fn vaut() -> u32 { lents() }\n" + ("fn lents() -> u32 { compte().len() as u32 + mac::un!() } #[derive(mac::Compte)] pub struct Derivee;\n" if plus else LENT)
    for n, deps, src, fin in ([("aide", [], AIDE + LENT, ""), ("mac", ["aide"], MAC, "[lib]\nproc-macro = true\n[build-dependencies]\naide = { path = \"../aide\" }\n")] if plus else []) + [("bas", ["mac"] if plus else [], bas, ""), ("milieu", ["bas"], MILIEU, ""), ("haut", ["milieu", "bas"], HAUT, ""), ("prog", ["haut", "milieu"], PROG, "")]:
        os.makedirs(f"{d}/{n}/src", exist_ok=True); f = "main.rs" if n == "prog" else "lib.rs"
        open(f"{d}/{n}/src/{f}", "w").write(src + (E[v.get(n, "bon")].replace("pub ", "pub(crate) ") if n == "mac" else E[v.get(n, "bon")]).replace("@", n) + "\n")
        open(f"{d}/{n}/Cargo.toml", "w").write(f'[package]\nname = "{n}"\nversion = "0.1.0"\nedition = "2021"\n[dependencies]\n' + "".join(f'{x} = {{ path = "../{x}" }}\n' for x in deps) + fin)
    if plus: open(d + "/mac/build.rs", "w").write('fn main() { println!("cargo:rustc-env=DU_SCRIPT={}", aide::texte(5)); }\n')
    open(d + "/Cargo.toml", "w").write('[workspace]\nresolver = "2"\nmembers = [' + ("\"aide\", \"mac\", " if plus else "") + '"bas", "milieu", "haut", "prog"]\n[profile.dev]\nincremental = false\n')
def env(c, tot): return {**{k: v for k, v in os.environ.items() if not k.startswith("CARGO") or k == "CARGO_HOME"}, "RUSTC": f"{R}/tc/{c}/bin/rustc", "RUSTC_WRAPPER": "", "CARGO_BUILD_RUSTC_WRAPPER": "", "CARGO_NET_OFFLINE": "true", "CARGO_SPARE_UNITS": "0", "CARGO_MAGASIN": "0", "CARGO_SEMIS": "0", "RUSTFLAGS": "-Clinker-features=-lld",
    "CARGO_EARLY_INTERFACES": "1" if tot else "0", "CARGO_LOG": "cargo::compiler::job_queue::stages=debug" if tot else "off", "CARGO_TERM_COLOR": "never", "RUST_BACKTRACE": "0", **({"LD_LIBRARY_PATH": f"{R}/tc/{c}/lib"} if os.path.exists(f"{R}/tc/{c}/lib/libgit2.so.1.9") else {})}
AVANCE = re.compile(r"^.*(starts ahead of|abandoning|Blocking waiting|no version information).*\n", re.M)
# Ce que Cargo dit à la fin d'une crate vient après son code, pendant que la suivante parle déjà : sa place dépend de la vitesse, avec ou sans départ en avance.
FIN = re.compile(r'^(warning: `.*` \(.*\) generated .*|\{"reason":"compiler-artifact".*|warning: build failed, waiting for other jobs.*)\n', re.M)
def propre(s): s = re.sub(r"in \d+\.\d+s|\d+m \d+s", "", AVANCE.sub("", s)); return FIN.sub("", s) + "\n".join(sorted(x for x in FIN.findall(s) if "waiting for" not in x))
def fichiers(d):
    h = {}
    for r, _, F in os.walk(d + "/target"):
        for f in F:
            if re.search(r"/(rmeta|rustc)\w{6}$", r): continue  # laissé par un rustc tué
            if re.search(r"\.(rlib|rmeta)$", f) or f in ("prog",): b = open(r + "/" + f, "rb").read(); h[os.path.relpath(r + "/" + f, d)] = hashlib.md5(re.sub(rb"\.[0-9a-z]{7}(?=\.rcgu)", b"", b)).hexdigest()
        if ".early" in r: h["reste " + r] = 1
    return h
def lance(d, c, tot, args): return subprocess.run([f"{R}/tc/{c}/bin/cargo", *args], cwd=d, env=env(c, tot), capture_output=True, text=True, timeout=120)
def cas(nom, v, args=("build",)):
    d = f"{D}/{nom}"; vus = []; avance = 0; ab = 0
    try:
        for c, tot in ((REF, False), (C, True)):
            shutil.rmtree(d, ignore_errors=True); ecrit(d, v); r = lance(d, c, tot, args); avance += len(re.findall("starts ahead of", r.stderr)); ab += len(re.findall(": abandoning ", r.stderr))
            x = [r.returncode, propre(r.stderr), propre(r.stdout), fichiers(d) if r.returncode == 0 or C == REF else None]
            if r.returncode == 0 and "check" not in args: x.append(subprocess.run([d + "/target/debug/prog"], capture_output=True, text=True).stdout)
            else: x[3] = None
            # En check, après une erreur, ce que disent les crates suivantes dépend de celles qui avaient commencé : c'était déjà le cas sans interface précoce
            if "check" in args and r.returncode: x[1] = x[1].split("error: could not compile")[0]
            vus.append(x)
        ok = vus[0] == vus[1] and (vus[1][0] == 0) == all(E[x] in (E["bon"], E["avertit"], E["publique"], E["opaque"]) for x in v.values() if not (x == "mono" and ("check" in args or v.get("mac") == x))); e = ""
        if not ok and vus[0] == vus[1]: e = f"code de retour {vus[0][0]} inattendu\n{vus[0][1][-1500:]}"
        elif not ok: e = "\n".join(f"--- sans\n{s}\n--- avec\n{t}" for s, t in zip(*vus) if s != t)[:3500]
        return nom, ok, (avance, ab), e
    finally: shutil.rmtree(d, ignore_errors=True)
def coupe(nom, sig, t):  # arrêté au milieu, puis repris : le même résultat qu'un build sans interruption
    d = f"{D}/{nom}"
    try:
        ecrit(d, {}); p = subprocess.Popen([f"{R}/tc/{C}/bin/cargo", "build"], cwd=d, env=env(C, True), stdout=subprocess.DEVNULL, stderr=open(d + ".trace", "w"), start_new_session=True); time.sleep(t); fini = p.poll() is not None
        if sig == signal.SIGKILL: p.kill()
        else: os.killpg(p.pid, sig)
        p.wait(); fin = time.time() + 15
        while time.time() < fin and subprocess.run(["pgrep", "-f", d + "/"], capture_output=True).stdout: time.sleep(.05)
        reste = subprocess.run(["pgrep", "-af", d + "/"], capture_output=True, text=True).stdout
        trace = open(d + ".trace").read(); os.remove(d + ".trace"); r = lance(d, C, True, ("build",)); a_ = (r.returncode, fichiers(d)); s = subprocess.run([d + "/target/debug/prog"], capture_output=True, text=True).stdout if r.returncode == 0 else r.stderr
        shutil.rmtree(d); ecrit(d, {}); r = lance(d, C, False, ("build",)); b_ = (r.returncode, fichiers(d)); ok = a_ == b_ and not reste
        return nom + (" (déjà fini)" if fini else ""), ok, (len(re.findall("starts ahead of", trace)), 0), "" if ok else f"{s[-1500:]}\n{reste}\n{set(a_[1].items()) ^ set(b_[1].items())}"
    finally: shutil.rmtree(d, ignore_errors=True)
def tache(T): return T[0](*T[1:])
L = [(cas, f"{x}-{y}", {"bas": x, "milieu": y}) for x, y in itertools.product(E, E)]
L += [(cas, f"haut-{x}", {"haut": x}) for x in E] + [(cas, f"trois-{x}", {"bas": "avertit", "milieu": "avertit", "haut": x, "prog": "avertit"}) for x in E]
for m, args in (("j1", ("build", "-j1")), ("continue", ("build", "--keep-going")), ("json", ("build", "--message-format=json")), ("verbeux", ("build", "-v"))):
    L += [(cas, f"{m}-{x}-{y}", {"bas": x, "milieu": y}, args) for x, y in (("bon", "bon"), ("avertit", "avertit"), ("emprunt", "avertit"), ("lint", "type"), ("avertit", "nom"), ("bon", "import"), ("type", "syntaxe"))]
L += [(cas, f"aide-{x}-mac-{y}", {"aide": x, "mac": y}) for x, y in [(x, "avertit") for x in E if x not in ("mono",)] + [("avertit", y) for y in E]]
L += [(cas, f"check-{x}-{y}-{z}", {"bas": x, "milieu": y, "haut": z}, ("check",)) for x, y, z in [(x, "avertit", "bon") for x in E] + [("avertit", y, "bon") for y in E] + [("bon", "avertit", z) for z in E]]
L += [(coupe, f"{'tue' if s == signal.SIGKILL else 'ctrl-c'}-{t}", s, t) for s in (signal.SIGKILL, signal.SIGINT) for t in (.1, .2, .3, .4, .5, .6, .8, 1.0)]
L = list({x[1]: x for x in L if K in x[1]}.values()); n = e = 0; AV = {}; t0 = time.time()
with cf.ThreadPoolExecutor(J) as ex:
    for nom, ok, avance, quoi in ex.map(tache, L):
        n += 1; AV[nom] = avance
        if not ok: e += 1; print(f"ÉCHEC {nom}\n{quoi}" if e < 6 else f"ÉCHEC {nom}", flush=True)
sans = sorted(k for k, v in AV.items() if not v[0]); print(f"{n} cas, {e} échecs, {time.time() - t0:.0f} s ; crates parties en avance : {sum(v[0] for v in AV.values())} en tout, dans {n - len(sans)} cas ; abandonnées : {sum(v[1] for v in AV.values())}, dans {sum(v[1] > 0 for v in AV.values())} cas"); print("sans aucun départ en avance :", ", ".join(sans)[:1500]); shutil.rmtree(D, ignore_errors=True); sys.exit(e > 0 or n == 0)
