pub fn q(b: bool) -> impl Fn() -> u8 { if b { || 1 } else { || 2u16 } }
