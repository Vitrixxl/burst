fn main() {
    println!("cargo::rerun-if-changed=build.rs");
    std::fs::write(std::env::var("OUT_DIR").unwrap() + "/m.rs", "pub fn premier<T: Copy>(v: &[T]) -> T {\n    v[0]\n}\n").unwrap();
}
