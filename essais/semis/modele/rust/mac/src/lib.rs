//! Une macro qui ne regarde que ce qu'on lui donne.
use proc_macro::TokenStream;
#[proc_macro]
pub fn double(x: TokenStream) -> TokenStream {
    format!("({x}) * 2").parse().unwrap()
}
