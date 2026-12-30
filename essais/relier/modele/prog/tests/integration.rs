#[test]
fn lance_le_programme() {
    let r = std::process::Command::new(env!("CARGO_BIN_EXE_autre")).output().unwrap();
    println!("{}", String::from_utf8(r.stdout).unwrap());
    println!("construit {} {}", env!("CONSTRUIT"), bas::lance_asynchrone(2));
}
