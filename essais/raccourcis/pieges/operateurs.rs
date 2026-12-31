use std::ops::Add;
struct L(u32);
impl Add<L> for u32 { type Output = u32; fn add(self, o: L) -> u32 { self + o.0 } }
pub fn a(x: u32, y: u64, z: f32) {
    let _ = x + y; let _ = x + L(1); let _ = x + 1; let _ = x + 1.0; let _ = z + 1; let _ = x << y; let _ = y >> x;
    let _ = x == y; let _ = x < 3; let _ = 1 + x; let _ = 1 + L(2); let _ = true & 1; let _ = 'a' < 'b'; let _ = 'a' + 1;
    let mut w = x; w += y; w += 1; w += &2; w <<= y; w += L(3); let _ = &x + &1; let _ = !z; let _ = -x;
}
