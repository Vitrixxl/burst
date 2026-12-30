include!(concat!(env!("OUT_DIR"), "/table.rs"));
pub fn special() -> bool { cfg!(special) }
