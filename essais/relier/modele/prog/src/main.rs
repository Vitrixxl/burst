use std::panic::catch_unwind;

fn panique(nom: &str, f: impl FnOnce() + std::panic::UnwindSafe) {
    eprintln!("-- {nom}");
    println!("{nom} : {}", if catch_unwind(f).is_err() { "panique" } else { "rien" });
}

fn main() {
    println!("prive {} {}", bas::appelle_prive(3), milieu::relais(3));
    println!("generique {} {}", bas::generique("x", false), milieu::relais_generique(1.5, false));
    println!("fermeture {}", bas::generique_a_fermeture(&[1i32, 2]));
    println!("en_ligne {} {}", bas::en_ligne(&[5], 0), haut::ligne_de_panique(1));
    println!("const {} {} {:?} {}", bas::TAILLE, haut::DEDUIT, milieu::tableau(), bas::INCLUS);
    println!("statiques {:?} {} {}", bas::TABLE, bas::NOM, *bas::PARESSEUX);
    println!("suite {:?}", haut::elements());
    println!("via {} {}", haut::via(5), bas::via_privee(6u8));
    println!("ferme {}", bas::ferme(3)(4));
    println!("futur {:?} {} {}", haut::futur(), bas::lance_asynchrone(8), bas::execute(bas::asynchrone(1)));
    println!("ou {}", bas::ou());
    println!("double {} {}", bas::double!(21), haut::double_de(4));
    println!("echelle {}", bas::echelle());
    println!("boite {:?} {} {}", milieu::copie(&bas::Boite::new(7)), milieu::taille_boite(), bas::Boite::new(1).somme());
    println!("formes {} {} {}", haut::formes(), haut::cotes(), haut::decrit_carre());
    println!("garde {}", std::mem::needs_drop::<bas::Gardee>());
    drop(bas::garde());
    println!("couleurs {} {} {}", haut::nom_couleur(0), haut::nom_couleur(1), haut::mesure());
    println!("vecteurs {} {}", milieu::vecteurs(), bas::avec_vecteur(4));
    println!("macro {} {}", mac::reponse!(), milieu::averti());
    let carre: Box<dyn Fn() -> f64> = Box::new(|| bas::Forme::aire(&bas::Carre(4.0)));
    println!("dynamique {}", haut::dynamique(&carre));
    panique("generique", || drop(bas::generique(1u8, true)));
    panique("relais", || drop(milieu::relais_generique('c', true)));
    panique("index", || drop(haut::ligne_de_panique(9)));
    // Les lignes du débogage, pour nos fonctions seulement.
    let trace = bas::trace_generique(0u64);
    let lignes: Vec<&str> = trace.lines().collect();
    for w in lignes.windows(2) {
        if (w[0].contains("bas::") || w[0].contains("prog::")) && w[1].trim().starts_with("at ") {
            println!("{} {}", w[0].trim().split_once(' ').unwrap().1, w[1].trim());
        }
    }
}
