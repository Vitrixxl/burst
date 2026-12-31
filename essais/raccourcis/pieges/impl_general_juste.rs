// L'impl général s'applique, mais la clause passe devant : tout est juste.
trait Foo { fn n(&self) -> u32; }
impl<T: Clone> Foo for T { fn n(&self) -> u32 { 1 } }
fn demande<T: Foo>(x: &T) -> u32 { x.n() }
pub fn a<T: Foo>(x: T) -> u32 { demande(&x) }
pub fn b<T: Clone>(x: T) -> u32 { demande(&x) }
pub fn c<T>(x: T) -> u32 { demande(&x) } // faux : rien ne dit T: Clone
