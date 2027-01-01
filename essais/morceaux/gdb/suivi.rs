// À suivre sous gdb : chaque ligne « // ici » est un point d'arrêt
use std::cell::Cell;
use std::collections::BTreeMap;
use std::sync::atomic::{AtomicU64, Ordering::SeqCst};
static COMPTE: AtomicU64 = AtomicU64::new(5);
static TABLE: [u16; 4] = [10, 20, 30, 40];
static mut BRUTE: i64 = -3;
thread_local! { static LOCALE: Cell<u32> = const { Cell::new(77) }; }
#[derive(Debug, Clone)] pub struct Point { pub x: i32, pub y: i32 }
#[derive(Debug)] pub enum Sorte { Vide, Un(u8), Deux { a: u64, b: bool } }
pub trait Parle { fn dit(&self, n: u32) -> u32; }
mod calcul {
    use super::*;
    #[inline(never)] pub fn addition(a: i32, b: i32) -> i32 { let somme = a + b; std::hint::black_box(&somme); let double = somme * 2;
        std::hint::black_box(double) // ici
    }
    #[inline(never)] pub fn point(p: &Point, k: i32) -> Point { let q = Point { x: p.x * k, y: p.y + k }; std::hint::black_box(&q);
        q // ici
    }
    #[inline(never)] pub fn sorte(s: &Sorte) -> u64 { let r = match s { Sorte::Vide => 0, Sorte::Un(n) => *n as u64, Sorte::Deux { a, b } => a + *b as u64 }; std::hint::black_box(&r);
        r // ici
    }
    #[inline(never)] pub fn recursif(n: u32, acc: u32) -> u32 { let suite = acc * 3 + n; std::hint::black_box(&suite); if n == 0 {
            return suite // ici
        }
        let r = recursif(n - 1, suite); std::hint::black_box(&r);
        r ^ 1 }
}
mod listes {
    use super::*;
    #[inline(never)] pub fn somme(v: &[u16]) -> u32 { let mut t = 0u32; for (i, x) in v.iter().enumerate() { t += *x as u32 * i as u32; std::hint::black_box(&t);
            COMPTE.fetch_add(1, SeqCst); // ici
        } t }
    #[inline(never)] pub fn generique<T: std::fmt::Debug + Clone>(t: T, n: usize) -> Vec<T> { let v = vec![t; n]; std::hint::black_box(&v);
        v // ici
    }
    #[inline] fn petite(x: u32) -> u32 { let y = x.wrapping_mul(7); std::hint::black_box(&y);
        y + 1 // ici
    }
    #[inline(never)] pub fn avec_petite(x: u32) -> u32 { petite(x) + petite(x + 1) }
    #[inline(never)] pub fn carte(n: u32) -> BTreeMap<u32, u32> { let mut m = BTreeMap::new(); for i in 0..n { m.insert(i, i * i); }
        std::hint::black_box(m) // ici
    }
}
mod objets {
    use super::*;
    pub struct Chien { pub age: u8 } pub struct Chat(pub u16);
    impl Parle for Chien { #[inline(never)] fn dit(&self, n: u32) -> u32 { let r = self.age as u32 * n; std::hint::black_box(&r);
        r // ici
    } }
    impl Parle for Chat { #[inline(never)] fn dit(&self, n: u32) -> u32 { let r = self.0 as u32 + n; std::hint::black_box(&r);
        r // ici
    } }
    #[inline(never)] pub fn tous(l: &[Box<dyn Parle>], f: &dyn Fn(u32) -> u32) -> u32 { let t = l.iter().map(|p| p.dit(4)).sum::<u32>(); let u = f(t); std::hint::black_box(&u);
        LOCALE.set(u); // ici
        u }
}
#[inline(never)] fn brute(k: i64) -> i64 { unsafe { BRUTE += k; let v = BRUTE; std::hint::black_box(&v);
        v // ici
    } }
fn main() {
    let p = calcul::point(&Point { x: 3, y: 4 }, 5); println!("{} {p:?}", calcul::addition(p.x, p.y));
    println!("{}", [Sorte::Vide, Sorte::Un(9), Sorte::Deux { a: 1 << 40, b: true }].iter().map(calcul::sorte).sum::<u64>()); println!("{}", calcul::recursif(5, 1));
    println!("{} {:?} {:?} {}", listes::somme(&TABLE), listes::generique(p.clone(), 2), listes::generique("é", 3), listes::avec_petite(6)); println!("{:?}", listes::carte(4));
    let l: Vec<Box<dyn Parle>> = vec![Box::new(objets::Chien { age: 7 }), Box::new(objets::Chat(300)), Box::new(objets::Chien { age: 2 })]; let m = 3; println!("{}", objets::tous(&l, &|x| x * m + 1));
    println!("{} {} {}", brute(-4), COMPTE.load(SeqCst), LOCALE.get());
}
