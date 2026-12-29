pub enum E { A, B(u8), C } fn p(e: E) -> u8 { match e { E::A => 1, E::B(n) => n } } pub fn q() -> u8 { p(E::C) }
