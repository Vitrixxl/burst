//! Une bibliothèque compilée sans optimisation, que `prog.rs` reprend avec `-Clto` : il lui faut du bitcode LLVM.
pub static BASE: i32 = 40;
pub trait Forme { fn aire(&self) -> f64; }
pub struct Carre(pub f64);
impl Forme for Carre { fn aire(&self) -> f64 { self.0 * self.0 } }
pub fn boite(c: f64) -> Box<dyn Forme> { Box::new(Carre(c)) }
#[inline(never)] pub fn ajoute(x: i32) -> i32 { BASE + x }
pub fn generique<T: std::fmt::Debug>(t: T) -> String { format!("{t:?}") }
