use outil::*;
use std::sync::atomic::Ordering::Relaxed;

#[used]
#[unsafe(link_section = "liste")]
static ELEMENT: u32 = 11;
#[used]
#[unsafe(link_section = "mots")]
static MOT: &str = "premier mot";
unsafe extern "C" { static __start_mots: &'static str; static __stop_mots: &'static str; }
fn mots() -> Vec<&'static str> { let (a, b) = (&raw const __start_mots, &raw const __stop_mots); (0..unsafe { b.offset_from(a) }).map(|i| unsafe { *a.offset(i) }).collect() }
unsafe extern "C" { static __start_liste: u32; static __stop_liste: u32; fn publique() -> u32; }
fn liste() -> Vec<u32> { let (a, b) = (&raw const __start_liste, &raw const __stop_liste); (0..unsafe { b.offset_from(a) }).map(|i| unsafe { *a.offset(i) }).collect() }

fn main() {
    if std::env::args().nth(1).as_deref() == Some("dort") { std::thread::sleep(std::time::Duration::from_secs(4)); println!("encore {}", calcule(1)); return; }
    println!("{} {} {} {}", calcule(20), fil(), fil(), nom(1));
    println!("{} {} {} {}", compte(), compte(), premiers(), LANCES.load(Relaxed));
    for f in formes() { println!("{} {} {}", f.nom(), f.aire(), f.double()); }
    println!("déroulé {}", deroule(5));
    println!("{} {} {}", genere(3), mot(4), mot(9));
    println!("{} {} {}", memes(), choisit(false)(1), fils());
    println!("{} {} {}", asm::assemble(4), natif::double(21), natif::par_c(5));
    println!("{:?} {:?} {}", liste(), mots(), unsafe { publique() });
    let v: Vec<u64> = (0..5).map(calcule).collect();
    println!("{v:?}");
    casse(std::hint::black_box(8));
}
