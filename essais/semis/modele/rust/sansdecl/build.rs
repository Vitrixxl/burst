fn main() {
    let t = std::fs::read_to_string("note.txt").unwrap();
    println!("cargo:rustc-env=NOTE={}", t.trim());
}
