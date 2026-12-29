mod m { pub struct S { x: u8 } fn f() {} } pub fn q(s: m::S) -> u8 { m::f(); s.x }
