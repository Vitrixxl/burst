#![feature(rustc_private)]
extern crate rustc_driver;
fn main() -> std::process::ExitCode { rustc_driver::main() }
