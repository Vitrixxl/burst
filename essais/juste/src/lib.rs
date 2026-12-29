//! Ce qu'un backend rapide pourrait casser sans rien dire : paniques, destructeurs, SIMD, entiers larges, flottants.
use std::arch::x86_64::*;
use std::cell::Cell;
thread_local!(pub static CHUTES: Cell<u32> = const { Cell::new(0) });
pub struct Chute;
impl Drop for Chute { fn drop(&mut self) { CHUTES.with(|c| c.set(c.get() + 1)); } }
#[inline(never)] pub fn panique(n: u32) -> u32 { let _a = Chute; let _b = Chute; if n > 3 { panic!("trop grand : {n}") } n }
/// Des intrinsèques que Cranelift ne connaît pas toutes.
#[target_feature(enable = "avx2,bmi2,fma")]
pub unsafe fn vecteurs(a: &[u8; 32], b: &[f32; 8]) -> (i32, u64, [f32; 8], [u8; 32]) { unsafe {
    let v = _mm256_loadu_si256(a.as_ptr().cast());
    let s = _mm256_shuffle_epi8(v, _mm256_set1_epi8(3));
    let m = _mm256_movemask_epi8(_mm256_cmpgt_epi8(v, _mm256_set1_epi8(16)));
    let p = _pdep_u64(0b1011, 0xF0F0) + _pext_u64(0xABCD, 0xFF00);
    let f = _mm256_loadu_ps(b.as_ptr());
    let r = _mm256_fmadd_ps(f, f, _mm256_set1_ps(1.0));
    let d = _mm256_dp_ps::<0xFF>(r, f);
    let mut o = [0f32; 8]; _mm256_storeu_ps(o.as_mut_ptr(), d);
    let mad = _mm256_madd_epi16(_mm256_maddubs_epi16(v, s), _mm256_set1_epi16(2));
    let mut q = [0u8; 32]; _mm256_storeu_si256(q.as_mut_ptr().cast(), _mm256_packus_epi16(mad, s));
    (m, p, o, q)
} }
#[cfg(test)] mod tests {
    use super::*; use std::panic::catch_unwind;
    #[test] fn rattrape() { CHUTES.with(|c| c.set(0)); assert!(catch_unwind(|| panique(9)).is_err()); assert_eq!(CHUTES.with(|c| c.get()), 2); assert_eq!(panique(2), 2); }
    #[test] #[should_panic(expected = "trop grand")] fn attendue() { panique(4); }
    #[test] fn dans_un_fil() { assert!(std::thread::spawn(|| panique(7)).join().is_err()); }
    #[test] fn relance() { let r = catch_unwind(|| { let _c = Chute; std::panic::resume_unwind(Box::new(7u8)) }); assert_eq!(*r.unwrap_err().downcast::<u8>().unwrap(), 7); }
    #[test] fn debordement() { assert!(catch_unwind(|| { let v = std::hint::black_box(255u8); v + 1 }).is_err()); assert!(catch_unwind(|| { let v = vec![1]; v[std::hint::black_box(3)] }).is_err()); }
    #[test] fn simd() { if !is_x86_feature_detected!("avx2") { return }
        let a: [u8; 32] = std::array::from_fn(|i| i as u8); let b = [1., 2., 3., 4., 5., 6., 7., 8.];
        let (m, p, o, q) = unsafe { vecteurs(&a, &b) };
        assert_eq!(m, 0xFFFE0000u32 as i32); assert_eq!(p, 0b1011_0000 + 0xAB); assert_eq!(o[0], 110.); assert_eq!(o[4], 1222.); assert_eq!((q[0], q[1], q[8], q[16], q[24]), (36, 0, 255, 255, 255)); }
    #[test] fn memchr_() { let t = "a".repeat(5000) + "zé" + &"b".repeat(77); assert_eq!(memchr::memchr(b'z', t.as_bytes()), Some(5000)); assert_eq!(memchr::memmem::find(t.as_bytes(), "zéb".as_bytes()), Some(5000)); assert_eq!(memchr::memrchr(b'a', t.as_bytes()), Some(4999)); }
    #[test] fn sha() { use sha2::*; assert_eq!(format!("{:x}", Sha256::digest(b"abc")), "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"); }
    #[test] fn json() { let v: serde_json::Value = serde_json::from_str(r#"{"a":[1,2.5,-3e10],"b":null}"#).unwrap(); assert_eq!(v["a"][2], -3e10); assert_eq!(v.to_string(), r#"{"a":[1,2.5,-30000000000.0],"b":null}"#); }
    #[test] fn larges() { let x = std::hint::black_box(u128::MAX / 7); assert_eq!(x % 1_000_003, (u128::MAX / 7) % 1_000_003); assert_eq!((x >> 65) as u64, 1317624576693539401); assert_eq!(std::hint::black_box(2f64).powf(0.5), 2f64.sqrt()); assert_eq!((std::hint::black_box(-5i32)).rem_euclid(3), 1); assert_eq!(std::hint::black_box(300f32) as u8, 255); }
    #[test] fn table() { let mut m = hashbrown::HashMap::new(); for i in 0..10_000u32 { m.insert(i, i * 2); } for i in (0..10_000).step_by(2) { m.remove(&i); } assert_eq!(m.len(), 5000); assert_eq!(m[&9999], 19998); }
}
