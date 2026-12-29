struct A<const N: usize>; impl<const N: usize> A<N> { const OK: () = assert!(N > 3); fn f() { Self::OK } } pub fn q() { A::<2>::f() }
