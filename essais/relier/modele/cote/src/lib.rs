/// Une bibliothèque C : elle contient le code des autres crates, comme un programme.
#[unsafe(no_mangle)]
pub extern "C" fn cote(x: i32) -> i32 {
    bas::appelle_prive(x) + haut::via(x as i16)
}
