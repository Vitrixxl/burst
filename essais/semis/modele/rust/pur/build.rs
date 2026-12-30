fn main() {
    println!("cargo::rerun-if-changed=build.rs");
    println!("cargo::rerun-if-changed=table");
    println!("cargo::rustc-check-cfg=cfg(special)");
    println!("cargo::rustc-cfg=special");
    let mut noms: Vec<_> = std::fs::read_dir("table").unwrap().map(|e| e.unwrap().file_name().into_string().unwrap()).collect();
    noms.sort();
    std::fs::write(std::env::var("OUT_DIR").unwrap() + "/table.rs", format!("pub const TABLE: &[&str] = &{noms:?};\npub fn hors(i: usize) -> &'static str {{ TABLE[i] }}\n")).unwrap();
}
