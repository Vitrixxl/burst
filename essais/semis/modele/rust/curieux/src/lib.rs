//! Une macro qui lit un fichier sans le dire à personne.
use proc_macro::TokenStream;
#[proc_macro]
pub fn liste(_: TokenStream) -> TokenStream {
    let d = std::env::var("CARGO_MANIFEST_DIR").unwrap();
    let t = std::fs::read_to_string(format!("{d}/liste.txt")).unwrap();
    format!("{t:?}").parse().unwrap()
}
