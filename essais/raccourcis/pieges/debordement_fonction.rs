// Prouver `T: Foo` par la clause oblige aussi à évaluer l'impl général, qui déborde.
trait Foo {}
struct Bar<T>(T);
impl<T> Foo for T where Bar<T>: Foo {}
fn demande<T: Foo>() {}
fn appelle<T: Foo>() { demande::<T>() }
