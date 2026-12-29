// Exemple réduit par ddmin.py (chaîne coupure4) : remplacer `0` par `(|| 0)()` dans `journal` change le hachage d'interface de
// la crate, alors qu'aucun fait ne change et que rien de visible n'a bougé. Pas faux, mais recompile les dépendants pour rien.
// Chacun des morceaux restants est nécessaire (le retirer fait disparaître la différence). Cause non trouvée.
#![allow(unused)]
pub use formes::*;
mod interne {
#[derive(Debug, Clone, PartialEq, Default)]
pub struct Secret {
    pub a: u8,
    pub b: u32,
}

pub fn journal(_: &str) -> usize {
    0
}

pub struct Garde(pub &'static str);
}
pub mod formes {
use crate::interne::{Garde, Secret, journal};

pub trait Forme {
    const COTES: usize = 0;
    fn aire(&self) -> f64;
    fn nom(&self) -> String {
        "forme".to_string()
    }
}
}
