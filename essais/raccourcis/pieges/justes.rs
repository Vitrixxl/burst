// Que du code juste : chaque raccourci doit y être pris, et rien n'être refusé.
use std::{collections::HashMap, fmt::Debug, ops::Add, rc::Rc};
#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)] pub struct P(pub u8, pub u16);
#[derive(Clone, Debug, PartialEq, Default)] pub struct G<T>(pub Vec<T>, pub Option<T>);
pub struct L(pub u32); impl Add<L> for u32 { type Output = u32; fn add(self, o: L) -> u32 { self + o.0 } }
pub trait Forme { type S: Debug; fn aire(&self) -> f64; fn nom<'a>(&'a self, x: &'a str) -> &'a str { x } fn s(&self) -> Self::S; fn va<F: Fn(u8) -> u8>(&self, f: F) -> u8 where Self: Sized; }
impl Forme for P { type S = u8; fn aire(&self) -> f64 { self.0 as f64 * 2.0 } fn s(&self) -> u8 { self.0 } fn va<F: Fn(u8) -> u8>(&self, f: F) -> u8 { f(self.0) } }
impl<T: Debug + Clone> Forme for G<T> { type S = Option<T>; fn aire(&self) -> f64 { 0.0 } fn s(&self) -> Option<T> { self.1.clone() } fn va<F: Fn(u8) -> u8>(&self, f: F) -> u8 { f(0) } }
pub fn tout<T: Forme + Clone, U>(x: &T, m: &mut HashMap<P, Vec<U>>, u: U) -> (f64, usize) where U: Into<String> + Clone {
    let y = x.clone(); let n; if y.aire() > 1.0 { n = 1 } else { n = 2 }
    m.entry(P(1, 2)).or_default().push(u.clone()); let s: String = u.into(); (x.aire() + y.aire(), s.len() + n)
}
pub fn dynamique(v: &[Box<dyn Fn(u32) -> u32>], r: Rc<dyn Debug>) -> u32 { let mut t = 0; for f in v { t += f(1) + L(2); } drop(format!("{r:?}")); t }
pub fn emprunte<'a>(v: &'a mut Vec<String>, k: usize) -> &'a mut String { if v.len() <= k { v.resize(k + 1, String::new()); } &mut v[k] }
pub async fn attend(x: &str) -> usize { let y = x.to_owned(); std::future::ready(()).await; y.len() }
pub fn itere<'a, I>(i: I) -> impl Iterator<Item = &'a str> where I: IntoIterator<Item = &'a String> { i.into_iter().map(|s| s.as_str()).filter(|s| !s.is_empty()) }
pub const fn table<const N: usize>() -> [u8; N] { let mut t = [0; N]; let mut i = 0; while i < N { t[i] = i as u8; i += 1; } t }
