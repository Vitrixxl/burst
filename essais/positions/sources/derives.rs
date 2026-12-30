use std::fmt::Debug;

#[derive(Debug, Clone, PartialEq, PartialOrd, Default, Hash)]
pub struct A {
    pub x: u32,

    pub y: String,
}

pub fn utilise(a: &A) -> bool {
    let inutile = 4;
    a.clone() == A::default() && a.x > 2
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash, PartialOrd, Ord)]
#[repr(u8)]
pub enum Couleur {
    Rouge,

    Vert(u8),
}

impl Couleur {
    pub fn melange(self, v: &[u8]) -> u8 {
        #[derive(Debug, Clone)]
        struct Locale<T: Debug>(T);

        let l = Locale(v[2]);
        println!("{l:?} {:?}", l.clone());
        match self {
            Couleur::Rouge => v[0],
            Couleur::Vert(n) => n + v[1],
        }
    }
}

/// Une forme.
#[derive(Clone, Debug)]
#[must_use]
pub struct Forme<'a, T: Clone + 'a> {
    pub couleur: Couleur,
    pub reste: &'a [T],
}

pub fn formes(a: A) -> Forme<'static, u8> {
    println!("{a:?}");
    Forme { couleur: Couleur::Vert(a.x as u8), reste: &[] }.clone()
}
