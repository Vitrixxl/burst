#![feature(negative_impls)]
#[derive(Clone, Copy)] struct P(u8);
#[derive(Clone)] struct N(u8);
#[derive(Clone, Copy)] struct G<T>(T);
struct M; impl !Send for M {}
fn deux<T>(_: T, _: T) {}
fn envoie<T: Send>(_: T) {}
pub fn a(p: P, n: N, g: G<u8>, h: G<String>, r: &mut u8, s: &str, m: M) {
    deux(p, p); deux(n, n); deux(g, g); deux(h, h); deux(r, r); deux(s, s); envoie(m); envoie(g); envoie(h);
}
