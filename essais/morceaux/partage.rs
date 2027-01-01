// Tout ce que des morceaux doivent se partager : sections à nous, constructeurs, #[used], statiques qui se citent, adresses, variables de fil avec destructeur, vtables, déroulement de pile
use std::any::Any;
use std::cell::{Cell, RefCell};
use std::sync::atomic::{AtomicU32, AtomicUsize, Ordering::SeqCst};
use std::sync::{LazyLock, Mutex, OnceLock};
type F = fn(u32) -> u32;
#[repr(C)] pub struct Entree { nom: &'static str, f: F, n: &'static AtomicU32 }
unsafe impl Sync for Entree {}
macro_rules! module { ($($m:ident $k:literal)*) => { $(mod $m { use super::*;
    static N: AtomicU32 = AtomicU32::new($k);
    #[used] #[unsafe(link_section = "mes_entrees")] static ICI: Entree = Entree { nom: stringify!($m), f: calcule, n: &N };
    #[used] #[unsafe(link_section = ".init_array")] static INIT: extern "C" fn() = { extern "C" fn i() { CONSTRUITS.fetch_add($k, SeqCst); } i };
    #[repr(align(4096))] pub struct Page([u8; 64]);
    static PAGE: Page = Page([$k as u8; 64]);
    thread_local! { static LOCAL: RefCell<Jeton> = RefCell::new(Jeton(stringify!($m), 0)); static SIMPLE: Cell<u32> = const { Cell::new($k) }; }
    #[inline(never)] pub fn calcule(x: u32) -> u32 {
        let avant = N.fetch_add(1, SeqCst); // ici
        let t = LOCAL.with_borrow_mut(|j| { j.1 += x; j.1 });
        SIMPLE.set(SIMPLE.get().wrapping_mul(3) + 1);
        TOTAL.fetch_add(x as usize, SeqCst); note(stringify!($m), avant);
        t ^ autre(SIMPLE.get(), $k)
    }
    #[inline(never)] fn autre(a: u32, b: u32) -> u32 {
        let somme = a.rotate_left(b % 31) ^ N.load(SeqCst); // ici
        if somme % 7 == 3 { suite(somme % 100) } else { PAGE.0[b as usize % 64] as u32 + somme % 1000 }
    }
    #[inline(never)] pub fn suite(n: u32) -> u32 { if n < 3 { n } else { pair(n - 1) + PAGE.0[0] as u32 } }
    #[inline(never)] fn pair(n: u32) -> u32 { if n < 2 { n } else { suite(n - 2) ^ 1 } }
    #[inline(never)] pub fn adresses() -> [usize; 3] { [&TOTAL as *const _ as usize, &MAILLON_A as *const _ as usize, &raw const EXPORTEE as usize] }
    #[inline(never)] pub fn page() -> bool { (&PAGE as *const _ as usize) % 4096 == 0 && PAGE.0[63] == $k as u8 }
    #[inline(never)] pub fn forme() -> Box<dyn Forme> { Box::new(Cote([$k; 3])) }
    pub struct Cote([u32; 3]);
    impl Forme for Cote { fn aire(&self) -> u32 { self.0.iter().sum::<u32>() + N.load(SeqCst) % 2 } fn tout(&self) -> &dyn Any { self } }
    impl Drop for Cote { fn drop(&mut self) { note(concat!("fin ", stringify!($m)), self.0[1]); } }
    #[inline(never)] pub fn tombe(p: u32) -> u32 { let _garde = Cote([p; 3]); if p > 2 { panic!("{} tombe à {p}", stringify!($m)) } else { super::descend(p + 1, $k) } }
})* const MODULES: &[(&str, F, fn() -> [usize; 3], fn() -> bool, fn() -> Box<dyn Forme>, F)] = &[$((stringify!($m), $m::calcule, $m::adresses, $m::page, $m::forme, $m::tombe)),*]; } }
module! { aa 1 bb 2 cc 3 dd 4 ee 5 ff 6 gg 7 hh 8 ii 9 jj 10 kk 11 ll 12 }
static CONSTRUITS: AtomicU32 = AtomicU32::new(0);
static TOTAL: AtomicUsize = AtomicUsize::new(0);
static DETRUITS: AtomicUsize = AtomicUsize::new(0);
static JOURNAL: Mutex<Vec<(&'static str, u32)>> = Mutex::new(Vec::new());
static PARESSEUX: LazyLock<Vec<String>> = LazyLock::new(|| { TOTAL.fetch_add(1000, SeqCst); (0..5).map(|i| format!("p{i}")).collect() });
static UNE_FOIS: OnceLock<u32> = OnceLock::new();
#[unsafe(no_mangle)] pub static mut EXPORTEE: [u64; 3] = [7, 8, 9];
pub struct Maillon { v: u32, suivant: &'static Maillon }
static MAILLON_A: Maillon = Maillon { v: 1, suivant: &MAILLON_B };
static MAILLON_B: Maillon = Maillon { v: 2, suivant: &MAILLON_C };
static MAILLON_C: Maillon = Maillon { v: 3, suivant: &MAILLON_A };
pub trait Forme { fn aire(&self) -> u32; fn tout(&self) -> &dyn Any; }
pub struct Jeton(&'static str, u32);
impl Drop for Jeton { fn drop(&mut self) { DETRUITS.fetch_add(1 + self.0.len() * 100, SeqCst); } }
unsafe extern "C" { #[link_name = "__start_mes_entrees"] static DEBUT: Entree; #[link_name = "__stop_mes_entrees"] static FIN: Entree; }
#[inline(never)] fn note(s: &'static str, n: u32) {
    let mut j = JOURNAL.lock().unwrap_or_else(|e| e.into_inner()); // ici
    j.push((s, n));
}
#[inline(never)] fn descend(p: u32, k: u32) -> u32 { let i = (k as usize * 5 + p as usize) % MODULES.len(); MODULES[i].5(p) }
#[inline(never)] #[unsafe(link_section = ".text.a_nous")] fn section_a_nous(x: u32) -> u32 { x * 2 + UNE_FOIS.get_or_init(|| 40) }
#[inline(never)] fn boucle() -> u32 { let (mut m, mut s) = (&MAILLON_A, 0); for i in 0..10 { s = s * 3 + m.v * i; m = m.suivant; } s }
fn main() {
    println!("constructeurs {}", CONSTRUITS.load(SeqCst));
    let e = unsafe { let (d, f) = (&raw const DEBUT, &raw const FIN); std::slice::from_raw_parts(d, f.offset_from(d) as usize) };
    let mut noms: Vec<_> = e.iter().map(|e| (e.nom, (e.f)(3), e.n.load(SeqCst))).collect(); noms.sort(); println!("section {} {noms:?}", e.len());
    for tour in 0..3 { let r: Vec<u32> = MODULES.iter().enumerate().map(|(i, m)| m.1(i as u32 + tour)).collect(); println!("{r:?}"); }
    let a = aa::adresses(); println!("adresses {} pages {}", MODULES.iter().all(|m| m.2() == a), MODULES.iter().all(|m| m.3()));
    unsafe { EXPORTEE[1] += 1; println!("{:?}", *(&raw const EXPORTEE)); }
    let f: Vec<_> = MODULES.iter().map(|m| m.4()).collect(); println!("{:?} {} {}", f.iter().map(|x| x.aire()).collect::<Vec<_>>(), f[2].tout().is::<cc::Cote>(), f[3].tout().is::<cc::Cote>()); drop(f);
    println!("{} {} {} {:?}", boucle(), section_a_nous(1), PARESSEUX.len(), PARESSEUX[3]);
    let fils: Vec<_> = (0..4).map(|k| std::thread::spawn(move || MODULES.iter().skip(k).step_by(2).map(|m| m.1(k as u32)).fold(0u32, |a, b| a.wrapping_mul(7) ^ b))).collect();
    let _ = fils.into_iter().map(|f| f.join().unwrap()).count(); println!("détruits {}", DETRUITS.load(SeqCst));
    for k in [1, 6, 11] { let r = std::panic::catch_unwind(|| descend(0, k)); println!("{:?}", r.err().and_then(|e| e.downcast_ref::<String>().cloned())); }
    let mut j = JOURNAL.lock().unwrap().clone(); println!("{} {:?}", j.len(), &j[j.len() - 12..]); j.sort(); println!("{:?} total {}", &j[..6], TOTAL.load(SeqCst));
}
