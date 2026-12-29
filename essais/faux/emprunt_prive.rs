pub fn q() { p() } fn p() { let mut v = vec![1]; let a = &v[0]; v.push(2); println!("{a}"); }
