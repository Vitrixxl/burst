pub const COMMUN: &str = include_str!("../../../donnees/commun.txt");
pub fn milieu(x: i32) -> i32 {
    let inutile = 3;
    mac::double!(bas::appelle_prive(x) + 1)
}
pub fn generique(n: u32) -> u32 {
    bas::generique(if n > 0 { Some(n) } else { None })
}
