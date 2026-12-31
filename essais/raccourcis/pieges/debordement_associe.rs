trait Foo { type Sortie; }
struct Bar<T>(T);
impl<T> Foo for T where Bar<T>: Foo { type Sortie = u8; }
trait Tr { fn m<T>(x: T) -> u8 where T: Foo<Sortie = u8>; }
impl Tr for u8 { fn m<T>(_: T) -> u8 where T: Foo<Sortie = u8> { 0 } }
fn f<T: Foo<Sortie = u8>>(x: T::Sortie) -> u8 { x }
