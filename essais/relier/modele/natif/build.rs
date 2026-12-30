use std::process::Command;
fn main() {
    let o = std::env::var("OUT_DIR").unwrap();
    let lance = |c: &str, a: &[&str]| assert!(Command::new(c).args(a).status().unwrap().success());
    lance("cc", &["-c", "-O1", "src/natif.c", "-o", &format!("{o}/natif.o")]);
    let _ = std::fs::remove_file(format!("{o}/libnatif_c.a"));
    lance("ar", &["crsD", &format!("{o}/libnatif_c.a"), &format!("{o}/natif.o")]);
    println!("cargo:rustc-link-search=native={o}\ncargo:rustc-link-lib=static=natif_c\ncargo:rerun-if-changed=src/natif.c\ncargo:rerun-if-changed=build.rs");
}
