macro_rules! m { ($a:ident) => { fn $a() -> u8 { 300 } } } m!(z); m!(1 2); pub fn q() { z(); }
