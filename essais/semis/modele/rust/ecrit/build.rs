// Écrit hors de son dossier : dans le dépôt, comme un script qui lance un autre outil, et à côté du programme, comme ort ou sdl2.
fn main() {
    println!("cargo::rerun-if-changed=build.rs");
    std::fs::create_dir_all("../../dist").unwrap();
    std::fs::write("../../dist/page.txt", "page").unwrap();
    let out = std::path::PathBuf::from(std::env::var("OUT_DIR").unwrap());
    std::fs::write(out.ancestors().nth(4).unwrap().join("a-cote.txt"), "à côté").unwrap();
}
