fn main() {
    println!("cargo:rustc-env=CONSTRUIT={}", outil::valeur());
    // L'éditeur de liens s'en plaint à chaque fois : son message doit être répété, et une seule fois.
    println!("cargo:rustc-link-arg-bin=autre=-Wl,-z,nimporte");
    println!("cargo:rerun-if-changed=build.rs");
}
