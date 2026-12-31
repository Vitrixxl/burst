//! La crate du bas : tout ce qu'une crate peut laisser voir aux autres.
use std::fmt::Debug;
use std::sync::LazyLock;

mod interne;
pub mod formes;
pub use formes::*;

fn prive(x: i32) -> i32 {
    x + 1
}

pub fn appelle_prive(x: i32) -> i32 {
    prive(x) * 2
}

pub fn avec_vecteur(n: u32) -> usize {
    let v: Vec<u32> = (0..n).collect();
    v.len()
}

/// Sa ligne se voit dans une panique.
pub fn generique<T: Debug>(x: T, panique: bool) -> String {
    let s = format!("<{x:?}>");
    if panique {
        panic!("generique({x:?})");
    }
    s
}

pub fn generique_a_fermeture<T: Copy + Into<i64>>(v: &[T]) -> i64 {
    v.iter().map(|x| (*x).into() * 2).sum()
}

#[inline]
pub fn en_ligne(v: &[i32], i: usize) -> i32 {
    v[i] + 10
}

pub const TAILLE: usize = 3;
const FACTEUR: i32 = 5;

pub const fn calcule(n: usize) -> usize {
    n * 2 + 1
}

pub fn multiplie<T: Into<i32>>(x: T) -> i32 {
    x.into() * FACTEUR
}

pub fn via_privee<T: Into<i32>>(x: T) -> i32 {
    auxiliaire(x.into())
}

fn auxiliaire(x: i32) -> i32 {
    x - 100
}

pub static TABLE: [i32; 3] = [1, 2, 3];
pub static NOM: &str = "bas";
pub static PARESSEUX: LazyLock<String> = LazyLock::new(|| {
    let morceaux = ["a", "b"];
    morceaux.iter().map(|m| m.to_uppercase()).collect()
});
pub const INCLUS: &str = include_str!("texte.txt");

pub fn suite() -> impl Iterator<Item = i32> {
    (0..4).map(|x| x * 3)
}

pub fn ferme(k: i32) -> impl Fn(i32) -> i32 {
    move |x| x + k
}

pub async fn asynchrone(x: i32) -> i32 {
    let a = pas(x).await;
    a + 1
}

async fn pas(x: i32) -> i32 {
    std::future::ready(x * 2).await
}

pub fn lance_asynchrone(x: i32) -> i32 {
    execute(cachee(x))
}

async fn cachee(x: i32) -> i32 {
    std::future::ready(x - 1).await
}

pub fn execute<F: Future>(f: F) -> F::Output {
    let mut f = std::pin::pin!(f);
    let mut cx = std::task::Context::from_waker(std::task::Waker::noop());
    loop {
        if let std::task::Poll::Ready(x) = f.as_mut().poll(&mut cx) {
            return x;
        }
    }
}

pub fn ou() -> String {
    let l = std::panic::Location::caller();
    format!("{}:{}", l.file().rsplit('/').next().unwrap(), l.line())
}

#[macro_export]
macro_rules! double {
    ($e:expr) => {
        $crate::aide($e) * 2
    };
}

#[doc(hidden)]
pub fn aide(x: i32) -> i32 {
    x
}

#[cfg(feature = "grand")]
pub fn echelle() -> i32 {
    100
}
#[cfg(not(feature = "grand"))]
pub fn echelle() -> i32 {
    1
}

pub fn trace_generique<T: Debug>(_: T) -> String {
    std::backtrace::Backtrace::force_capture().to_string()
}

#[unsafe(no_mangle)]
pub extern "C" fn symbole_c() -> i32 {
    31
}

/// Personne ne la voit, mais l'éditeur de liens doit la garder.
#[used]
static MARQUE: [u8; 12] = *b"marque-privA";

pub fn marque() -> u8 {
    MARQUE[11]
}

#[allow(dead_code)]
#[inline]
fn masquee() -> i32 {
    61
}

pub fn encore<T: Into<i32>>(x: T) -> i32 {
    x.into() - 7
}

#[allow(dead_code)]
const MASQUE: i32 = 81;

impl Carre {
    #[allow(dead_code)]
    fn masque(&self) -> i32 {
        71
    }
}
