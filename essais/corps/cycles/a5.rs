const A: usize = B; const B: usize = A; struct Q([u8; A]); fn f() -> [u8; B] { [0; B] } fn main() { let _ = f(); let _q: Option<Q> = None; }
