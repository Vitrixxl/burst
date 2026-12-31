use std::process::Command;
fn main() {
    let o = std::env::var("OUT_DIR").unwrap();
    println!("cargo::rerun-if-changed=src/natif.c");
    assert!(Command::new("cc").args(["-g", "-O1", "-fPIC", "-c", "src/natif.c", "-o", &format!("{o}/natif.o")]).status().unwrap().success());
    let _ = std::fs::remove_file(format!("{o}/libnatifc.a"));
    assert!(Command::new("ar").args(["crs", &format!("{o}/libnatifc.a"), &format!("{o}/natif.o")]).status().unwrap().success());
    println!("cargo::rustc-link-search=native={o}");
    println!("cargo::rustc-link-lib=static=natifc");
}
