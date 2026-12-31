unsafe extern "C" { fn natif_double(x: i32) -> i32; fn natif_rappel(f: extern "C" fn(i32) -> i32, x: i32) -> i32; }
extern "C" fn rappel(x: i32) -> i32 { x + 100 }
pub fn double(x: i32) -> i32 { unsafe { natif_double(x) } }
pub fn par_c(x: i32) -> i32 { unsafe { natif_rappel(rappel, x) } }
