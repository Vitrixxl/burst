#[test]
fn lance() {
    let sortie = std::process::Command::new(env!("CARGO_BIN_EXE_prog")).output().unwrap();
    println!("{}", env!("CARGO_BIN_EXE_prog"));
    assert!(sortie.status.success());
}
#[test]
fn rate() {
    assert_eq!(bas::appelle_prive(1), 12);
}
