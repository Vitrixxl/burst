trait T { const X: u32; } struct S; impl T for S { const X: u32 = Y; } const Y: u32 = S::X; const Z: u32 = Y; fn main() { println!("{Z}"); }
