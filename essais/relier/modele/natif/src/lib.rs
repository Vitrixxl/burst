unsafe extern "C" {
    fn natif_c() -> i32;
}
pub fn natif() -> i32 {
    unsafe { natif_c() }
}
