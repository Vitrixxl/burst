use crate::interne::{Garde, Secret, journal};

pub trait Forme {
    const COTES: usize = 0;
    fn aire(&self) -> f64;
    fn nom(&self) -> String {
        "forme".to_string()
    }
}

#[derive(Debug, Clone, Copy, PartialEq)]
pub struct Carre(pub f64);

#[derive(Debug, Clone, PartialEq, Default)]
pub struct Boite {
    pub visible: u8,
    secret: Secret,
}

impl Boite {
    pub fn new(b: u32) -> Boite {
        journal("new");
        Boite { visible: 1, secret: Secret { a: 2, b } }
    }
    pub fn somme(&self) -> u32 {
        self.secret.a as u32 + self.secret.b
    }
}

impl Forme for Carre {
    const COTES: usize = 4;
    fn aire(&self) -> f64 {
        self.0 * self.0
    }
}

impl Forme for Boite {
    fn aire(&self) -> f64 {
        1.5
    }
}

pub struct Gardee {
    #[allow(dead_code)]
    garde: Garde,
}

pub fn garde() -> Gardee {
    Gardee { garde: Garde("gardée") }
}

/// Choisi si le type n'a pas de `Decrit` à lui.
pub trait DecritParDefaut {
    fn decrit(&self) -> String;
}
impl<T> DecritParDefaut for &T {
    fn decrit(&self) -> String {
        "par défaut".to_string()
    }
}
pub trait Decrit {
    fn decrit(&self) -> String;
}

#[derive(Debug, Clone, Copy)]
pub enum Couleur {
    Rouge,
    Vert,
}

pub fn couleur(n: u32) -> Couleur {
    if n % 2 == 0 { Couleur::Rouge } else { Couleur::Vert }
}

pub type Mesure = f32;
