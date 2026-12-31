use std::cell::Cell;
use std::fmt::Debug;
use std::sync::atomic::{AtomicU32, Ordering::Relaxed};
thread_local! { static FIL: Cell<u32> = Cell::new(7); }
pub static TABLE: [&str; 3] = ["un", "deux", "trois"];
pub static COMPTE: AtomicU32 = AtomicU32::new(5);
pub static LANCES: AtomicU32 = AtomicU32::new(0);
const PREMIERS: &[u32] = &[2, 3, 5, 7];

pub fn calcule(x: u64) -> u64 { x * 2 + 1 }
pub fn fil() -> u32 { FIL.with(|f| { f.set(f.get() + 1); f.get() }) }
pub fn nom(i: usize) -> &'static str { TABLE[i] }
pub fn casse(x: u32) -> u32 { if x > 3 { panic!("trop grand : {x}") } x }
pub fn compte() -> u32 { COMPTE.fetch_add(1, Relaxed) }
pub fn premiers() -> u32 { PREMIERS.iter().sum() }

pub trait Forme { fn aire(&self) -> f64; fn nom(&self) -> String { "forme".to_string() } fn double(&self) -> f64 { self.aire() * 2.0 } }
pub struct Carre(pub f64);
pub struct Rond(pub f64);
impl Forme for Carre { fn aire(&self) -> f64 { self.0 * self.0 } fn nom(&self) -> String { "carré".into() } }
impl Forme for Rond { fn aire(&self) -> f64 { self.0 * self.0 * 3.0 } }
pub fn formes() -> Vec<Box<dyn Forme>> { vec![Box::new(Carre(2.0)), Box::new(Rond(1.0))] }

pub struct Garde(pub &'static str);
impl Drop for Garde { fn drop(&mut self) { println!("fin de {}", self.0); } }
pub fn deroule(x: u32) -> bool { std::panic::catch_unwind(|| { let _a = Garde("a"); let _b = Garde("b"); casse(x) }).is_err() }

pub fn montre<T: Debug + Clone>(t: &T) -> String { format!("<{:?}>", t.clone()) }
pub fn genere(x: u8) -> String { montre(&x) + &montre(&Some("s")) }

pub fn choisit(b: bool) -> fn(u64) -> u64 { if b { calcule } else { autre } }
pub fn autre(x: u64) -> u64 { x + 9 }
pub static FONCTIONS: [fn(u64) -> u64; 2] = [calcule, autre];
pub fn memes() -> bool { FONCTIONS[0] as usize == choisit(true) as usize && FONCTIONS[1] as usize == autre as fn(u64) -> u64 as usize }

pub fn mot(i: u32) -> &'static str { match i { 0 => "zéro", 1 => "un", 2 => "deux", 3 => "trois", 4 => "quatre", 5 => "cinq", 6 => "six", _ => "beaucoup" } }
pub fn fils() -> u64 { (0..4u64).map(|i| std::thread::spawn(move || calcule(i))).map(|h| h.join().unwrap()).sum() }

extern "C" fn au_depart() { LANCES.fetch_add(1, Relaxed); }
#[used]
#[unsafe(link_section = ".init_array")]
static DEPART: extern "C" fn() = au_depart;

#[unsafe(no_mangle)]
pub extern "C" fn publique() -> u32 { 40 }

// ajouts
