pub async fn q() -> u8 { let r = std::rc::Rc::new(1); p().await; *r } async fn p() {} pub fn z() { fn s<T: Send>(_: T) {} s(q()) }
