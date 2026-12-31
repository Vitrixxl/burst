pub fn a(c: bool) { let x: u8; if c { x = 1 } x = 2; let y; loop { y = 1; if c { break } } let _ = (x, y); }
pub fn b(v: Vec<u8>) { let z; for i in v { z = i; } let w: String; { w = String::new(); } w = String::new(); let mut inutile = 1; let _ = inutile; }
pub fn c() { let x = 1; x = 2; let (p, mut q) = (1, 2); q += p; p = q; let s; match q { 1 => s = "a", _ => {} } println!("{s}"); }
pub fn d(n: u8, m: String) { n = 1; drop(m); m = String::new(); let f = || { n = 2; }; }
