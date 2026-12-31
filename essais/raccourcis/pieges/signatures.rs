trait Tr<'a, X: ?Sized> { type S; fn a(&self, x: &'a X) -> &'a X; fn b<T: Clone>(t: T) -> T; fn c<'b>(&'b self, y: &'b str) -> &'b str; fn d(x: Vec<Self>) where Self: Sized; fn e() -> Self::S; }
struct A;
impl<'a, X> Tr<'a, X> for A { type S = u8; fn a(&self, x: &'a X) -> &'a X { x } fn b<T: Clone>(t: T) -> T { t } fn c<'b>(&'b self, y: &'b str) -> &'b str { y } fn d(x: Vec<Self>) {} fn e() -> u8 { 0 } }
struct B;
impl<'a> Tr<'a, str> for B { type S = [u8]; fn a(&self, x: &'a str) -> &'static str { x } fn b<T: Copy>(t: T) -> T { t } fn c<'b>(&self, y: &'b str) -> &'b str { y } fn d(x: Vec<A>) {} fn e() -> u8 { 0 } }
struct C<T>(T);
impl<'a, T> Tr<'a, T> for C<T> { type S = T; fn a(&self, x: &T) -> &'a T { x } fn b<U>(t: U) -> U { t } fn c<'b>(&'b self, y: &str) -> &'b str { y } fn d(x: Vec<C<T>>) {} fn e() -> T { loop {} } }
