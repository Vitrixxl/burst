#![feature(gca_min_const_items)]
#![allow(incomplete_features)]
pub fn a<T: Clone>(x: &T, v: &[u8]) -> (T, u8) { (x.clone(), v[0] + 1) }
