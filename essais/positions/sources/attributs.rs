use derive_a_nous::{Nomme, avec_un_autre, tel_quel, trace};

pub trait Nomme {
    fn nom(&self) -> &'static str;
}

#[derive(Nomme, Debug, Clone)]
pub struct Seul(pub u32);

#[derive(Debug, Nomme, Default)]
#[nomme(autre)]
#[derive(Clone)]
#[nomme(encore = "un")]
pub struct Aide {
    #[nomme(champ)]
    pub x: u32,

    pub y: Option<u8>,
}

#[tel_quel]
#[derive(Clone, Debug)]
#[tel_quel]
pub struct Entoure<T>(pub T);

#[trace]
pub async fn attend(v: &[u8]) -> u8 {
    let a = std::future::ready(v[0]).await;
    a + v[1]
}

#[avec_un_autre]
#[trace]
pub fn suit(v: &[u8]) -> u8 {
    let inutile = 1;
    v[3]
}

pub struct Service;

impl Service {
    #[trace]
    pub fn premier(&self, v: &[u8]) -> u8 {
        v[5]
    }

    #[tel_quel]
    #[trace]
    pub async fn second(&self, s: &str) -> Result<u32, std::num::ParseIntError> {
        let n = s.parse::<u32>()?;
        println!("{n} {:?}", Entoure(n).clone());
        Ok(n + Aide::default().clone().x)
    }
}

#[tel_quel]
impl Nomme for Service {
    #[trace]
    fn nom(&self) -> &'static str {
        Seul(3).clone().nom()
    }
}

#[tel_quel]
pub mod dedans {
    #[derive(Debug, Clone, super::Nomme)]
    pub struct Profond(pub u8);

    #[super::trace]
    pub fn fond(v: &[u8]) -> u8 {
        #[derive(Debug, Clone, Copy)]
        struct Ici(u8);
        let i = Ici(v[2]);
        println!("{i:?}");
        i.clone().0
    }

    use super::Nomme;
}
