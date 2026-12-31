use std::collections::HashMap;
struct R<'a, T: 'a>(&'a T); struct D<T: Clone>(T); struct K<const N: usize>([u8; N]);
struct S1; struct S2<'a>(&'a u8);
impl S1 {
    fn a(&self, x: D<S1>) {} fn b(x: D<String>) -> [str] { loop {} } fn c<'a, 'b>(x: &'a &'b u8) -> R<'a, &'b u8> { R(x) }
    fn d(x: Vec<str>) {} fn e(x: HashMap<Vec<u8>, D<Vec<S1>>>) {} fn f(self: Vec<Self>) {} fn g(self: &Box<Self>) {} fn h(x: K<{ 1 + 1 }>, y: K<"a">) {}
}
impl<'a> S2<'a> { fn a(x: &'static S2<'a>) -> &'static &'a u8 { &x.0 } fn b<'b: 'a>(&'b self) -> R<'a, S2<'b>> { R(self) } fn c(x: R<'static, S2<'a>>) {} }
