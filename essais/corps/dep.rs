use std::fmt; use std::future::Future; use std::ops::{Add, Deref, Index};
pub fn libre(x: u32) -> u32 { interne(x) + 1 }
fn interne(x: u32) -> u32 { x * 3 }
pub fn generique<T: fmt::Debug>(t: T) -> String { format!("<{}>", aide(&t)) }
fn aide<T: fmt::Debug>(t: &T) -> String { format!("{t:?}") }
#[inline] pub fn en_ligne(x: u32) -> u32 { x ^ 0x55 }
#[inline(always)] pub fn toujours(x: u32) -> u32 { profonde(x) }
pub fn profonde(x: u32) -> u32 { x.rotate_left(3) }
pub const fn constante(n: usize) -> usize { let mut i = 0; let mut s = 0; while i < n { s += pas(i); i += 1; } s }
const fn pas(i: usize) -> usize { i * i }
pub const fn au_loin(n: usize) -> usize { relais(n) + 1 } const fn relais(n: usize) -> usize { n * 2 }
pub const TABLE: [u8; constante(4)] = [7; constante(4)];
pub static TAILLE: usize = constante(5);
pub static RAPPEL: fn(u32) -> u32 = rappel; fn rappel(x: u32) -> u32 { x + 1000 }
pub struct Boite(pub Vec<u32>);
impl Boite { pub fn neuve() -> Self { Boite(vec![1, 2, 3]) } pub fn somme(&self) -> u32 { self.0.iter().map(|x| carre(*x)).sum() } pub fn jamais(&self) -> u32 { unreachable!("jamais") } }
fn carre(x: u32) -> u32 { x * x }
impl Drop for Boite { fn drop(&mut self) { println!("boite rendue {}", self.0.len()) } }
impl Deref for Boite { type Target = [u32]; fn deref(&self) -> &[u32] { &self.0 } }
impl Index<&str> for Boite { type Output = u32; fn index(&self, s: &str) -> &u32 { &self.0[s.len()] } }
impl fmt::Display for Boite { fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result { write!(f, "B{:?}", self.0) } }
#[derive(Clone, Debug, PartialEq, Default, Hash)] pub struct Derive { pub a: u8, pub b: String }
impl Add for Derive { type Output = u32; fn add(self, o: Self) -> u32 { self.a as u32 + o.a as u32 } }
pub trait Forme { fn aire(&self) -> f64; fn nom(&self) -> String { format!("forme de {}", arrondi(self.aire())) } fn inutile(&self) -> u8 { 9 } }
fn arrondi(x: f64) -> i64 { x.round() as i64 }
pub struct Carre(pub f64); pub struct Rond(pub f64);
impl Forme for Carre { fn aire(&self) -> f64 { self.0 * self.0 } fn nom(&self) -> String { "carré".into() } }
impl Forme for Rond { fn aire(&self) -> f64 { self.0 * self.0 * 3.0 } }
pub fn formes() -> Vec<Box<dyn Forme>> { vec![Box::new(Carre(2.0)), Box::new(Rond(1.0))] }
pub fn cachee(n: u32) -> impl Iterator<Item = u32> { (0..n).map(|x| double(x)) }
fn double(x: u32) -> u32 { x * 2 }
pub async fn attente(x: u32) -> u32 { suite(x).await + 1 } async fn suite(x: u32) -> u32 { x * 10 }
pub fn boite_futur(x: u32) -> std::pin::Pin<Box<dyn Future<Output = u32>>> { Box::pin(async move { attente(x).await }) }
pub fn fermeture() -> Box<dyn Fn(u32) -> u32> { let k = profonde(1); Box::new(move |x| x + k + dans(x)) } fn dans(x: u32) -> u32 { x / 2 }
pub fn imbriquee(x: u32) -> u32 { fn dedans(y: u32) -> u32 { y + 40 } dedans(x) }
pub fn avec_impl(x: u32) -> String { struct L(u32); impl fmt::Display for L { fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result { write!(f, "L{}", self.0) } } format!("{}", L(x)) }
macro_rules! nombres { ($($n:ident $t:ty),*) => { $( pub fn $n(x: $t) -> String { format!("{}:{}", stringify!($t), x) } impl Mesure for $t { fn mesure(&self) -> usize { std::mem::size_of::<$t>() } fn autre(&self) -> u8 { 1 } } )* } }
pub trait Mesure { fn mesure(&self) -> usize; fn autre(&self) -> u8; }
nombres!(un u8, deux u16, trois u32);
#[no_mangle] pub extern "C" fn exportee(x: i32) -> i32 { apres(x) } fn apres(x: i32) -> i32 { x - 5 }
thread_local! { pub static FIL: std::cell::Cell<u32> = std::cell::Cell::new(depart()); } fn depart() -> u32 { 77 }
pub fn morte(x: u32) -> u32 { if cfg!(windows) { seulement_windows(x) } else { x } } fn seulement_windows(x: u32) -> u32 { x + 9 }
pub unsafe fn dangereuse(p: *const u32) -> u32 { unsafe { *p } }
pub fn personne(x: u32) -> u32 { personne2(x) } fn personne2(x: u32) -> u32 { x }
pub fn regarde(x: u32) -> u32 { #[cfg(debug_assertions)] { let y: u32 = x; return y + 1; } #[cfg(not(debug_assertions))] { x + 2 } }
pub fn regarde_aussi() -> &'static str { if cfg!(debug_assertions) { "avec" } else { "sans" } }
#[cfg(debug_assertions)] pub const MODE: u8 = 1; #[cfg(not(debug_assertions))] pub const MODE: u8 = 0;
