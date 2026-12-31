const A: u32 = B; const B: u32 = C; const C: u32 = { D }; const D: u32 = A; fn main() { let x = [0u8; 3]; println!("{}{}", D, x.len()); }
