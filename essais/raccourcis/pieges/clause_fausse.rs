struct S<T>(T);
fn f<T: Clone>(x: T) -> T where S<Inconnu>: Clone { x.clone() }
fn g<T>(x: T) -> T where T: Clone, Inconnu: Clone { x.clone() }
fn h<T>(x: &T) -> T where T: Clone + Manquant<u8> { x.clone() }
