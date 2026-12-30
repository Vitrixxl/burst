fn main() {
    println!("{} {}", bas::appelle_prive(1), milieu::milieu(4));
    if std::env::args().count() > 1 { milieu::generique(0); }
}
#[test]
fn petit() { assert_eq!(bas::appelle_prive(1), 2); }
