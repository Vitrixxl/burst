extern crate proc_macro;
use proc_macro::*;

/// Son code est placé tantôt sur l'appel, tantôt sur les mots de l'élément.
#[proc_macro_derive(Nomme, attributes(nomme))]
pub fn nomme(entree: TokenStream) -> TokenStream {
    let mut mots = entree.into_iter().skip_while(|t| !matches!(t, TokenTree::Ident(i) if ["struct", "enum"].contains(&i.to_string().as_str())));
    mots.next();
    let nom = mots.next().unwrap();
    let texte = Literal::string(&nom.to_string());
    let mut code: TokenStream = "#[automatically_derived] impl Nomme for".parse().unwrap();
    code.extend([nom.clone()]);
    let mut corps: TokenStream = "fn nom(&self) -> &'static str { let inutile = 3; let v: Vec<u8> = Vec::new(); if v.len() > 7 { panic!(\"trop\") } }".parse().unwrap();
    let mut texte = TokenTree::from(texte);
    texte.set_span(nom.span());
    corps = corps
        .into_iter()
        .map(|t| match t {
            TokenTree::Group(g) if g.delimiter() == Delimiter::Brace => {
                let mut dedans = g.stream();
                dedans.extend([texte.clone()]);
                TokenTree::from(Group::new(Delimiter::Brace, dedans))
            }
            t => t,
        })
        .collect();
    code.extend([TokenTree::from(Group::new(Delimiter::Brace, corps))]);
    code
}

/// Rend l'élément tel quel, précédé ou non d'un autre.
#[proc_macro_attribute]
pub fn tel_quel(_: TokenStream, element: TokenStream) -> TokenStream {
    element
}

#[proc_macro_attribute]
pub fn avec_un_autre(_: TokenStream, element: TokenStream) -> TokenStream {
    let mut code: TokenStream = "pub const _: () = { fn cachee(v: &[u8]) -> u8 { v[4] } let _ = cachee; };".parse().unwrap();
    code.extend(element);
    code
}

/// Ajoute une première instruction, placée sur l'appel.
#[proc_macro_attribute]
pub fn trace(_: TokenStream, element: TokenStream) -> TokenStream {
    element
        .into_iter()
        .map(|t| match t {
            TokenTree::Group(g) if g.delimiter() == Delimiter::Brace => {
                let mut dedans: TokenStream = "let _debut = std::hint::black_box(1u8); let _suite = [1u8, 2][std::hint::black_box(0)];".parse().unwrap();
                dedans.extend(g.stream());
                let mut g2 = Group::new(Delimiter::Brace, dedans);
                g2.set_span(g.span());
                TokenTree::from(g2)
            }
            t => t,
        })
        .collect()
}
