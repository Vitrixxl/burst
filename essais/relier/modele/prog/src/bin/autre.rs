//! Un second programme, avec un avertissement à lui, qui ne montre que ce fichier.
fn main() {
    let oubliee = 1;
    println!("autre {} {}", haut::via(7), haut::decrit_carre());
    println!("natif {} symbole {}", natif::natif(), bas::symbole_c());
    println!("reexportee {} {}", haut::reponse_du_milieu(), milieu::reponse!());
    println!("marque {}", bas::marque());
}
