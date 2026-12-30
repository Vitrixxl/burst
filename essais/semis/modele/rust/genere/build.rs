use std::path::Path;
fn main() {
    let ici = std::env::var("CARGO_MANIFEST_DIR").unwrap();
    let sortie = std::env::var("OUT_DIR").unwrap();
    println!("cargo:rerun-if-changed=build.rs");
    println!("cargo:rerun-if-changed={ici}/donnees.txt");
    println!("cargo:rerun-if-changed=../../donnees/loin.txt");
    let d = std::fs::read_to_string(Path::new(&ici).join("donnees.txt")).unwrap() + &std::fs::read_to_string("../../donnees/loin.txt").unwrap();
    std::fs::write(Path::new(&sortie).join("gen.rs"), format!("pub const DONNEES: &str = {d:?};\npub const RACINE: &str = {ici:?};\npub fn panique() {{ panic!(\"générée\") }}\n")).unwrap();
}
