// Un petit programme par famille de faute : il doit voir les fautes 3 à 8 (seules ou torturées). Programme sans unsafe sauf les unions.
#![allow(warnings)]
use std::hint::black_box as bb; use std::panic::*;
#[repr(C)] #[derive(Clone, Copy)] union U { a: u64, b: [u8; 8], c: [u16; 4], d: [u32; 2] }
#[inline(never)] fn cheval(x: u64, y: u32) -> u64 { let mut u = U { a: x }; unsafe { u.c[2] = 7; let p = u.c[2]; u.d[1] = y; let q = u.c[2]; u.b[5] = 9; let r = u.c[2]; u.a ^= 1 << 40; let s = u.c[2]; (p as u64) << 48 | (q as u64) << 32 | (r as u64) << 16 | s as u64 } }
#[inline(never)] fn decale(a: u8, b: u16, n: u32) -> (u8, u16, i8) { let x = a ^ 0xff; let y = b ^ 0xffff; (x.wrapping_add(a) >> (n & 7), (y.wrapping_mul(3)) >> (n & 15), (x as i8) >> (n & 7)) }
#[inline(never)] fn tourne(n: u32, mut a: u64, mut b: u64, mut c: u64) -> u64 { let mut i = 0; while i < n { let t = a; a = b; b = c; c = t.wrapping_add(i as u64); if i & 1 == 0 { let t = a; a = c; c = t; } i += 1; } a ^ b.rotate_left(7) ^ c.rotate_left(21) }
#[inline(never)] fn echange(n: u32, mut a: u64, mut b: u64, mut c: u32, mut d: f64, mut e: f64) -> u64 { let mut i = 0; while i < n { let t = a; a = b; b = t; let f = d; d = e; e = f; i += 1; } let mut j = 0u32; while j < n { let t = c; c = j; j = j + 1; if t > 1000 { break; } } a ^ b << 3 ^ c as u64 ^ (d.to_bits() >> 2) ^ e.to_bits() }
#[inline(never)] fn rond(n: u32, mut a: u32, mut b: u32, mut c: u32) -> u32 { let mut i = 0; loop { if i == n { return a ^ b * 2 ^ c * 5; } i += 1; let t = c; c = b; b = a; a = t; } }
#[inline(never)] fn divise(x: u32, y: u32) -> u64 { let mut t = [x, y, x ^ y, 9]; let p = &mut t; p[0] = x + 1; p[1] = y | 1; let q = p[0] / p[1]; let r = p[0] % p[1]; let s = p[0]; p[2] = s / (r | 1); (q as u64) << 40 ^ (r as u64) << 20 ^ s as u64 ^ (t[2] as u64) << 9 ^ (t[1] as u64) << 50 }
#[inline(never)] fn boum(x: u32) -> u32 { if x % 3 == 0 { panic!() } x }
struct G<'a>(&'a std::cell::Cell<u64>, u64, u32); impl Drop for G<'_> { fn drop(&mut self) { self.0.set(self.0.get().rotate_left(9) ^ self.1 ^ self.2 as u64) } }
#[inline(never)] fn deroule(c: &std::cell::Cell<u64>, x: u32) -> u32 { let mut n = x; let g = G(c, x as u64 * 3, n); let mut k = 0; for i in 0..4 { let y = n.wrapping_mul(5) + i; let v = G(c, y as u64, i); k += boum(y); n = k ^ i; } n }
#[inline(never)] fn plein(a: [u64; 12], f: &dyn Fn(u64) -> u64) -> u64 { let [a0, a1, a2, a3, a4, a5, a6, a7, a8, a9, b0, b1] = a; let x = (a0 + a1) * (a2 ^ a3) + ((a4 - a5) * (a6 + a7) ^ (a8 * a9 + (b0 ^ b1) / (a0 | 1))); let y = (a1 ^ x) % (a2 | 1) + (a3 << (x & 31)) + ((a4 >> (y0(x) & 15)) ^ (a5 * (a6 ^ (a7 + (a8 ^ (a9 - (b0 % (b1 | 1)))))))); f(x ^ y) + x }
#[inline(never)] fn y0(x: u64) -> u64 { bb(x) }
fn main() { set_hook(Box::new(|_| {})); let c = std::cell::Cell::new(1);
 for i in 0..40u32 { let z = (i as u64).wrapping_mul(0x9E3779B97F4A7C15); println!("{:x} {:?} {:x} {:x}", cheval(z, !i), decale(i as u8 * 6, z as u16, i), tourne(i, z, !z, 5), divise(z as u32 >> 3, i)); println!("{:x} {}", echange(i, z, !z, 3, 1.5, -2.5), rond(i, 3, 5, 9)); let r = catch_unwind(AssertUnwindSafe(|| deroule(&c, i))); println!("{:?} {:x} {:x}", r.ok(), c.get(), plein(std::array::from_fn(|k| (z >> 40) + 100 - k as u64), &|x| x.rotate_left(i))); } }
