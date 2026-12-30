//! Rien d'ici ne sort de la crate, sauf ce que `formes` en montre.
#[derive(Debug, Clone, PartialEq, Default)]
pub struct Secret {
    pub a: u8,
    pub b: u32,
}

pub fn journal(_: &str) -> usize {
    0
}

pub struct Garde(pub &'static str);
