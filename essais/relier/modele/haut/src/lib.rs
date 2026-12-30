use bas::*;

pub fn decrit_carre() -> String {
    (&Carre(1.0)).decrit()
}

pub fn dynamique(f: &dyn Fn() -> f64) -> f64 {
    f()
}

pub fn cotes() -> usize {
    <Carre as Forme>::COTES
}

pub fn formes() -> String {
    format!("{} {} {}", Carre(2.0).nom(), Carre(3.0).aire(), Boite::new(1).nom())
}

pub const DEDUIT: usize = bas::calcule(bas::TAILLE);

pub fn double_de(x: i32) -> i32 {
    bas::double!(x)
}

pub fn elements() -> (Vec<i32>, usize) {
    let s = bas::suite();
    let n = std::mem::size_of_val(&s);
    (s.collect(), n)
}

pub fn ligne_de_panique(i: usize) -> i32 {
    bas::en_ligne(&[1, 2, 3], i)
}

pub fn futur() -> (i32, usize) {
    let f = bas::asynchrone(4);
    let n = std::mem::size_of_val(&f);
    (bas::execute(f), n)
}

pub fn mesure() -> usize {
    std::mem::size_of::<bas::Mesure>()
}

pub fn nom_couleur(n: u32) -> &'static str {
    match bas::couleur(n) {
        Couleur::Rouge => "rouge",
        Couleur::Vert => "vert",
    }
}

pub fn via(x: i16) -> i32 {
    bas::via_privee(x)
}

/// La macro vient de `mac`, réexportée par `milieu`, dont `haut` ne sait rien d'autre.
pub fn reponse_du_milieu() -> i32 {
    milieu::reponse!()
}

#[cfg(test)]
mod tests {
    #[test]
    fn essai() {
        println!("essai {} {}", super::via(3), bas::avec_vecteur(2));
    }
}
