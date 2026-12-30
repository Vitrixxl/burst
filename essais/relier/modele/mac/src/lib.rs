use proc_macro::TokenStream;
#[proc_macro]
pub fn reponse(_: TokenStream) -> TokenStream {
    outil::valeur().to_string().parse().unwrap()
}
