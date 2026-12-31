trait Foo {}
struct Bar<T>(T);
impl<T> Foo for T where Bar<T>: Foo {}
struct S<T: Foo>(T);
fn garde<T: Foo>(x: S<T>) -> S<T> { x }
struct V<T: Foo> { v: Vec<S<T>> }
