fn prend<F: Fn() -> bool>(_: F) {}
pub fn a() { let x = 1; let y = 2.0; prend(move || { let z = x; z }); prend(|| y) }
pub fn b() { let t = [1; 1]; let f = move || t; let g: &str = f(); let _ = g; }
pub fn c() { let mut n = 0; let mut f = || n += "a"; f(); n = 1; }
pub fn d() { let p = (1, 2.5); std::thread::spawn(|| p).join().unwrap().2; }
