//! Fonctions C à nombre d'arguments variable : des entiers et des pointeurs (Cranelift), puis des flottants (LLVM).
use std::ffi::{c_char, c_int, c_long};
unsafe extern "C" { fn snprintf(s: *mut c_char, n: usize, f: *const c_char, ...) -> c_int; fn syscall(n: c_long, ...) -> c_long; }
fn texte(b: &[c_char]) -> String { b.iter().take_while(|c| **c != 0).map(|c| *c as u8 as char).collect() }
pub fn entiers() -> String {
    let mut b = [0 as c_char; 160]; let p = std::hint::black_box(c"mot".as_ptr());
    let n = unsafe { snprintf(b.as_mut_ptr(), b.len(), c"%d %ld %s %u %lld %c %d %d %d %llu".as_ptr(), -7 as c_int, 1i64 << 40, p, u32::MAX, i64::MIN, b'z' as c_int, 1 as c_int, 2 as c_int, 3 as c_int, u64::MAX) };
    format!("{n} {}", texte(&b))
}
pub fn appel() -> bool { unsafe { syscall(39) as u32 == std::process::id() } }
#[cfg(flottant)] pub fn flottants() -> String {
    let mut b = [0 as c_char; 80]; let n = unsafe { snprintf(b.as_mut_ptr(), b.len(), c"%.3f %d %g".as_ptr(), 1.5f64, 4 as c_int, 1e30f64) }; format!("{n} {}", texte(&b))
}
fn main() { println!("{} {}", entiers(), appel()); #[cfg(flottant)] println!("{}", flottants()); }
