//! Tout en bas.
use std::fmt::Debug;
pub mod module;
fn prive(x: i32) -> i32 {
    x + 1
}
pub fn appelle_prive(x: i32) -> i32 {
    prive(x)
}
pub fn generique<T: Debug>(x: Option<T>) -> T {
    x.unwrap()
}
#[inline]
pub fn en_ligne(v: &[u8], i: usize) -> u8 {
    v[i] + 1
}
pub fn fichier() -> &'static str {
    file!()
}
#[track_caller]
pub fn ou() -> String {
    std::panic::Location::caller().to_string()
}
