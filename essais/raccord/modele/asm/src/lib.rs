pub fn assemble(x: u64) -> u64 { let y: u64; unsafe { std::arch::asm!("lea {}, [{} + 1]", out(reg) y, in(reg) x) }; y }
