use dep::*;
extern "C" { fn exportee(x: i32) -> i32; }
const LOIN: usize = constante(3) + au_loin(3);
fn tourne<F: std::future::Future>(f: F) -> F::Output { let mut f = Box::pin(f); let w = std::task::Waker::noop(); let mut c = std::task::Context::from_waker(&w); loop { if let std::task::Poll::Ready(x) = f.as_mut().poll(&mut c) { return x } } }
fn main() {
    println!("{} {} {} {} {}", libre(4), generique(Some(2)), en_ligne(3), toujours(9), LOIN); println!("{} {} {} {}", TABLE.len(), TAILLE, RAPPEL(1), (RAPPEL as fn(u32) -> u32)(2));
    { let b = Boite::neuve(); println!("{} {} {} {}", b.somme(), b, b.len(), b["a"]); }
    let d = Derive { a: 3, b: "x".into() }; println!("{:?} {} {}", d.clone(), d == Derive::default(), d.clone() + d);
    for f in formes() { println!("{} {}", f.nom(), f.aire()) } println!("{:?}", cachee(4).collect::<Vec<_>>());
    println!("{} {}", tourne(attente(2)), tourne(boite_futur(3))); println!("{} {} {}", fermeture()(5), imbriquee(1), avec_impl(6)); println!("{} {}", deux(5), 5u32.mesure());
    println!("{} {} {}", unsafe { exportee(3) }, FIL.with(|x| x.get()), morte(4)); println!("{}", unsafe { dangereuse(&8) });
}
