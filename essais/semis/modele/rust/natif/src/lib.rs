#[unsafe(no_mangle)]
pub extern "C" fn natif(x: i32) -> i32 {
    bas::appelle_prive(x)
}
