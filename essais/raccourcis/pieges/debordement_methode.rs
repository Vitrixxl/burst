trait Foo {}
struct Bar<T>(T);
impl<T> Foo for T where Bar<T>: Foo {}
trait Tr { fn m<T>(x: T) where T: Foo; }
impl Tr for u8 { fn m<T>(_: T) where T: Foo {} }
