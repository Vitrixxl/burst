// Aucune de ces options ne sert : l'avertissement doit les nommer toutes, un raccourci ne doit pas les « utiliser ».
#![feature(gca_min_const_items, generic_const_exprs, const_trait_impl, negative_impls, never_type)]
#![allow(incomplete_features)]
#[derive(Clone, Copy)] pub struct P<T>(T);
pub fn a<T: Clone>(x: &T, v: Vec<u8>, n: u32) -> (T, u32) { let y = x.clone(); let z = P(n); let w = z; drop(v); (y, w.0 + n * 2) }
pub fn b<T: Clone>(x: &T) -> (T, u32) { a(x, vec![1], 2) }
