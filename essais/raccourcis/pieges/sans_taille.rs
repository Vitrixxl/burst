use std::{fmt::Debug, rc::Rc, sync::Arc};
struct T0; #[derive(Debug)] struct T1;
trait Tr { fn f(&self) {} } impl Tr for T1 {}
pub fn a() {
    let _: &[u8] = &[1, 2, 3]; let _: Box<[u8]> = Box::new([1, 2]); let _: &dyn Debug = &T1; let _: &dyn Debug = &T0;
    let _: Rc<dyn Tr> = Rc::new(T1); let _: Rc<dyn Tr> = Rc::new(T0); let _: Arc<dyn Tr + Send> = Arc::new(T1);
    let _: &dyn Tr = &&T1; let _: Box<dyn Fn(u8) -> u8> = Box::new(|x| x); let _: Box<dyn Fn(u8) -> u8> = Box::new(|x: u16| x);
    let _: &[u8] = &vec![1]; let _: &[u16] = &[1u8]; let _: &str = &String::new(); let _: *const [u8] = &[1u8] as *const [u8; 1];
    let _: Option<&dyn Tr> = Some(&T1); let _: Option<Box<dyn Tr>> = Some(Box::new(T0));
}
