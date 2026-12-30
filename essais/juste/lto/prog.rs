extern crate aide;
fn main() {
    let r = std::panic::catch_unwind(|| { let v = vec![aide::ajoute(1)]; v[std::hint::black_box(3)] }).is_err();
    println!("{} {} {} {r}", aide::ajoute(2), aide::boite(1.5).aire(), aide::generique(Some("é")));
}
