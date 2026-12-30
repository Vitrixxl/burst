fn main() {
    println!("{} {} {} {}", bas::appelle_prive(1), milieu::milieu(2), bas::fichier(), bas::ou());
    println!("{:?} {} {} {:?}", chemin::DOSSIER, chemin::LONGUEUR, chemin::VERSION, chemin::ABSOLU);
    println!("{:?} {:?} {:?}", milieu::COMMUN, genere::DONNEES, genere::RACINE);
    println!("{:?} {} {:?} {:?} {:?}", pur::TABLE, pur::special(), sansdecl::NOTE, avecenv::RACINE, lit::LISTE);
    println!("{} {}", bas::module::du_module(), std::env::current_dir().unwrap().display());
    println!("{} {} {}", partage::ou(), modeles::premier(&[4]), natif::natif(3));
    println!("{} {}", ecrit::PAGE, ecrit::a_cote());
    // registre
    match std::env::args().nth(1).as_deref() {
        Some("generique") => drop(milieu::generique(0)),
        Some("ligne") => drop(bas::en_ligne(&[1], 3)),
        Some("genere") => genere::panique(),
        Some("pur") => drop(pur::hors(9)),
        Some("partage") => drop(partage::partage(&[1])),
        Some("modeles") => drop(modeles::premier::<u64>(&[])),
        Some("ici") => panic!("ici"),
        _ => {}
    }
}
