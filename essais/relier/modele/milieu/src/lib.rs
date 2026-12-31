pub use bas::{Boite, Carre, Forme};
pub use mac::reponse;

/// Une variable inutilisée : cet avertissement doit être répété quand la crate est sautée.
pub fn averti() -> i32 {
    let inutile = 3;
    7
}

pub fn relais(x: i32) -> i32 {
    bas::appelle_prive(x) + bas::multiplie(2i16)
}

pub fn relais_generique<T: std::fmt::Debug>(x: T, panique: bool) -> String {
    bas::generique(x, panique)
}

pub fn tableau() -> [u8; bas::TAILLE] {
    [9; bas::TAILLE]
}

pub fn taille_boite() -> usize {
    std::mem::size_of::<bas::Boite>()
}

pub fn copie(b: &Boite) -> Boite {
    b.clone()
}

pub fn vecteurs() -> usize {
    let v: Vec<u32> = (0..5).collect();
    v.len()
}

#[allow(dead_code)]
fn masquee() -> i32 {
    1000
}
#[allow(dead_code)]
const MASQUE: i32 = 3000;
trait Masque {
    #[allow(dead_code)]
    fn masque(&self) -> i32 {
        2000
    }
}
impl Masque for Carre {}
pub fn vue(c: &Carre) -> String {
    #[allow(unused_imports)]
    use bas::*;
    format!("{} {} {} {}", masquee(), MASQUE, c.masque(), bas::encore(1i16))
}
