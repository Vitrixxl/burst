// Ce qu'une coupe entre fonctions peut casser : ce qu'elles partagent sans que personne d'autre le voie
use std::cell::{Cell, RefCell};
use std::collections::{BTreeMap, HashMap};
use std::fmt::{self, Debug, Display};
use std::sync::atomic::{AtomicUsize, Ordering::*};
use std::sync::{Mutex, OnceLock};
mod etat {
    use super::*;
    static N: AtomicUsize = AtomicUsize::new(3);
    static mut BRUT: [u32; 4] = [1, 2, 3, 4];
    static M: Mutex<Vec<String>> = Mutex::new(Vec::new());
    static TABLE: [fn(u32) -> u32; 4] = [un, deux, trois, quatre];
    thread_local! { static T: RefCell<Vec<usize>> = const { RefCell::new(Vec::new()) }; static C: Cell<u8> = Cell::new(7); }
    #[used] static GARDE: [u8; 9] = *b"gardez-le";
    #[inline(never)] fn un(x: u32) -> u32 { N.fetch_add(1, SeqCst); x + 1 }
    #[inline(never)] fn deux(x: u32) -> u32 { N.fetch_add(2, SeqCst); if x > 50 { x } else { TABLE[(x as usize + 1) % 4](x * 2) } }
    #[inline(never)] fn trois(x: u32) -> u32 { unsafe { BRUT[x as usize % 4] += 1; BRUT[0] + BRUT[3] + x } }
    #[inline(never)] fn quatre(x: u32) -> u32 { M.lock().unwrap().push(format!("q{x}")); T.with_borrow_mut(|t| t.push(x as usize)); C.set(C.get() + 1); x ^ 5 }
    #[inline(never)] pub fn va(n: u32) -> u32 { (0..n).map(|i| TABLE[i as usize % 4](i)).fold(0, |a, b| a.wrapping_mul(31).wrapping_add(b)) }
    #[inline(never)] pub fn montre() -> String { unsafe { let b = BRUT; format!("{} {:?} {:?} {:?} {}", N.load(SeqCst), b, M.lock().unwrap(), T.with_borrow(|t| t.clone()), C.get()) } }
    #[unsafe(no_mangle)] pub extern "C" fn appelee_de_dehors(x: u32) -> u32 { va(x) ^ N.load(SeqCst) as u32 }
}
mod objets {
    use super::*;
    pub trait Forme: Debug { fn aire(&self) -> f64; fn nom(&self) -> &'static str { "sans nom" } }
    #[derive(Debug, Clone)] pub struct Carre(pub f64);
    #[derive(Debug, Clone)] pub struct Rond { pub r: f64 }
    impl Forme for Carre { fn aire(&self) -> f64 { self.0 * self.0 } fn nom(&self) -> &'static str { "carré" } }
    impl Forme for Rond { fn aire(&self) -> f64 { 3.0 * self.r * self.r } }
    impl Drop for Rond { fn drop(&mut self) { VUS.fetch_add(1, SeqCst); } }
    pub static VUS: AtomicUsize = AtomicUsize::new(0);
    #[inline(never)] pub fn toutes() -> Vec<Box<dyn Forme>> { (1..6).map(|i| if i % 2 == 0 { Box::new(Carre(i as f64)) as Box<dyn Forme> } else { Box::new(Rond { r: i as f64 }) }).collect() }
    #[inline(never)] pub fn somme(f: &[Box<dyn Forme>]) -> f64 { f.iter().map(|x| x.aire()).sum() }
}
mod textes {
    use super::*;
    pub enum Erreur { Vide, Trop(usize), Autre(Box<dyn std::error::Error>) }
    impl Display for Erreur { fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result { match self { Erreur::Vide => f.write_str("le texte est vide"), Erreur::Trop(n) => write!(f, "{n} mots, c'est trop"), Erreur::Autre(e) => write!(f, "autre : {e}") } } }
    #[inline(never)] pub fn mots(s: &str) -> Result<BTreeMap<String, usize>, Erreur> { if s.is_empty() { return Err(Erreur::Vide); } let mut m = BTreeMap::new(); for w in s.split_whitespace() { *m.entry(w.to_lowercase()).or_default() += w.len(); } if m.len() > 9 { return Err(Erreur::Trop(m.len())); } if let Some(n) = s.strip_prefix('#') { n.trim().parse::<i32>().map_err(|e| Erreur::Autre(e.into()))?; } Ok(m) }
    #[inline(never)] pub fn genre(c: char) -> &'static str { match c { 'a' | 'e' | 'i' | 'o' | 'u' | 'y' => "voyelle", '0'..='9' => "chiffre", ' ' => "blanc", c if c.is_alphabetic() => "consonne", _ => "le texte est vide" } }
}
fn cache() -> &'static HashMap<u32, String> { static C: OnceLock<HashMap<u32, String>> = OnceLock::new(); C.get_or_init(|| (0..20).map(|i| (i, format!("<{i}>"))).collect()) }
#[inline(never)] fn tombe(k: usize) -> u32 { let v = [1u32, 2, 3]; match k { 0 => v[k + std::hint::black_box(9)], 1 => "x".parse().unwrap(), 2 => None.expect("rien"), 3 => { let z = std::hint::black_box(0); 7 / z } _ => panic!("cas {k} {}", v.len()) } }
#[inline(never)] fn asm(x: u64) -> u64 { let y: u64; unsafe { std::arch::asm!("lea {y}, [{x} + {x}*2]", x = in(reg) x, y = out(reg) y) }; y }
#[inline(never)] fn grande<const N: usize>(a: [u64; N]) -> u64 { let mut t = a; t.sort_by(|x, y| y.cmp(x)); t.iter().enumerate().map(|(i, x)| x * i as u64).sum() }
fn main() {
    println!("{} {}", etat::va(40), etat::montre()); println!("{}", etat::appelee_de_dehors(9));
    let f = objets::toutes(); println!("{:?} {} {:?}", f, objets::somme(&f), f.iter().map(|x| x.nom()).collect::<Vec<_>>()); drop(f); println!("{}", objets::VUS.load(SeqCst));
    for s in ["", "un Deux un", "# 12", "# x", "a b c d e f g h i j k"] { match textes::mots(s) { Ok(m) => println!("{m:?}"), Err(e) => println!("{e}") } }
    println!("{:?}", "salut 42 !".chars().map(textes::genre).collect::<Vec<_>>()); println!("{} {}", cache()[&7], cache().len()); println!("{} {} {}", asm(14), grande([3, 1, 2]), grande([5; 40]));
    let h = std::thread::spawn(|| etat::va(8)); println!("{}", h.join().unwrap());
    for k in 0..5 { let r = std::panic::catch_unwind(|| tombe(k)); println!("{:?}", r.err().map(|e| e.downcast_ref::<String>().cloned().or(e.downcast_ref::<&str>().map(|s| s.to_string())))); }
    let e: Box<dyn Fn(u32) -> u32> = { let n = 5; Box::new(move |x| x * n + etat::va(3)) }; println!("{}", e(2)); std::process::exit(if etat::montre().len() > 5 { 3 } else { 0 });
}
