# patch7.py <mod.rs> : le générateur de uni7, torturé. RELECTURE="froid=,ordre=,regs=,peu=,sauve=,poison=,haut=,pilep=,pile=,oublie=,graine=,defaut="
import sys
p=sys.argv[1]; s=open(p).read()
def r(a,b,n=1):
    global s
    assert s.count(a)==n,(a,s.count(a)); s=s.replace(a,b)
r('''mod asm;
''','''mod asm;

/// Relecture : ce qui est bousculé, en pour cent ou en nombre. Rien sans la variable d'environnement.
struct Reglages { froid: u64, ordre: u64, regs: u64, peu: u64, sauve: u64, poison: u64, haut: u64, pilep: u64, pile: u64, oublie: u64, graine: u64, defaut: u64 }
static REGLAGES: std::sync::LazyLock<Reglages> = std::sync::LazyLock::new(|| {
    let texte = std::env::var("RELECTURE").unwrap_or_default();
    let lit = |nom: &str| texte.split(',').find_map(|x| x.strip_prefix(nom)?.strip_prefix('=')?.parse().ok()).unwrap_or(0);
    Reglages { froid: lit("froid"), ordre: lit("ordre"), regs: lit("regs"), peu: lit("peu"), sauve: lit("sauve"), poison: lit("poison"), haut: lit("haut"), pilep: lit("pilep"), pile: lit("pile"), oublie: lit("oublie"), graine: lit("graine"), defaut: lit("defaut") }
});
fn melange(x: u64) -> u64 {
    let x = (x ^ x >> 30).wrapping_mul(0xbf58_476d_1ce4_e5b9);
    let x = (x ^ x >> 27).wrapping_mul(0x94d0_49bb_1331_11eb);
    x ^ x >> 31
}
''')
r('''    pub(crate) srclocs: Vec<(u32, SourceLoc)>,
    pub(crate) call_sites: Vec<CallSite>,
}
''','''    alea: std::cell::Cell<u64>,
    pub(crate) srclocs: Vec<(u32, SourceLoc)>,
    pub(crate) call_sites: Vec<CallSite>,
}
''')
r('''            pads: Vec::new(),
            srclocs: Vec::new(),''','''            pads: Vec::new(),
            alea: Default::default(),
            srclocs: Vec::new(),''')
r('''        self.scan(func)?;

        self.asm.clear''','''        self.alea.set(melange(REGLAGES.graine << 40 ^ (func.dfg.num_values() as u64) << 20 ^ func.dfg.num_insts() as u64));
        self.scan(func)?;

        self.asm.clear''')
r('''        let is_cold = |block: &Block| func.layout.is_cold(*block);''','''        let graine = self.alea.get();
        let is_cold = |block: &Block| func.layout.is_cold(*block)
            || *block != entry && melange(graine ^ u64::from(block.as_u32()) << 8) % 100 < REGLAGES.froid;''')
r('''        let mut previous: Option<Block> = None;
        for &block in &self.order {''','''        if self.tire(REGLAGES.ordre) {
            for i in (2..self.order.len()).rev() {
                self.tire(1);
                let j = 1 + (self.alea.get() >> 16) as usize % i;
                self.order.swap(i, j);
            }
        }
        let mut previous: Option<Block> = None;
        for &block in &self.order {''')
r('''    /// An unused register, for a value or for the current instruction.
    fn alloc(&mut self, regs: u32) -> Reg {
''','''    fn tire(&self, pour_cent: u64) -> bool {
        if pour_cent == 0 { return false; }
        self.alea.set(melange(self.alea.get().wrapping_add(0x9e37_79b9_7f4a_7c15)));
        (self.alea.get() >> 8) % 100 < pour_cent
    }

    /// Entre deux instructions : tout ce qui est censé être mort est écrasé, ce qui est censé être retrouvable est retiré. Seulement des `mov` et des `lea`.
    fn bouscule(&mut self) {
        let r = &*REGLAGES;
        if r.sauve != 0 {
            for reg in 0..31u8 { if !self.is_free(reg) && self.tire(r.sauve) { self.evict(reg); } }
        }
        if self.tire(r.oublie) { self.copied = 0; }
        const ORDURE: i64 = 0x5a5a_5a5a_a5a5_a5a5u64 as i64;
        if self.tire(r.pilep) {
            for i in 0..self.free_slots.len() { let disp = self.free_slots[i]; self.asm.store_i(Size::B8, Mem { base: RBP, disp }, 0x5a5a_5a5a); }
        }
        for reg in 0..11u8 {
            if INT_REGS & 1 << reg == 0 { continue; }
            if self.is_free(reg) {
                if self.copied & 1 << reg == 0 && self.tire(r.poison) { self.asm.mov_ri(reg, ORDURE ^ i64::from(reg)); }
            } else if self.tire(r.haut) {
                let val = self.vals[self.regs[reg as usize] as usize];
                if val.size != Size::B8 { self.asm.mov_ri(R11, ORDURE << val.size.bits()); self.asm.lea_sum(Size::B8, reg, reg, R11); }
            }
        }
        if r.poison != 0 {
            self.asm.mov_ri(R11, ORDURE);
            self.asm.gpr_to_xmm(true, XMM15, R11);
            for reg in 16..31u8 { if self.is_free(reg) && self.copied & 1 << reg == 0 && self.tire(r.poison / 4) { self.asm.gpr_to_xmm(true, reg, R11); } }
        }
    }

    /// An unused register, for a value or for the current instruction.
    fn alloc(&mut self, regs: u32) -> Reg {
        if REGLAGES.peu != 0 || self.tire(REGLAGES.regs) {
            let possibles = regs & !self.locked;
            let n = if REGLAGES.peu != 0 { 0 } else { (self.alea.get() >> 32) as u32 % possibles.count_ones().max(1) };
            if let Some(reg) = (0..32u8).filter(|reg| possibles & 1 << reg != 0).nth(n as usize) {
                if !self.is_free(reg) { self.evict(reg); }
                self.lock(reg);
                self.copied &= !(1 << reg);
                return reg;
            }
        }
''')
r('''            if free != 0 && reg < 16 && !self.vals[value.index()].is_clean() {''','''            if free != 0 && reg < 16 && !self.vals[value.index()].is_clean() && !self.tire(REGLAGES.regs) {''')
r('''                self.locked = 0;
                self.free_slots.append(&mut self.freed_slots);
                self.set_srcloc(func.srcloc(inst), self.asm.pos());
''','''                self.locked = 0;
                self.free_slots.append(&mut self.freed_slots);
                if REGLAGES.pile == 1 { self.free_slots.clear(); }
                self.set_srcloc(func.srcloc(inst), self.asm.pos());
                self.bouscule();
''')
# fautes volontaires, pour savoir ce que les essais voient
r('val.uses != 1 || val.is_global {','val.uses != 1 || val.is_global && REGLAGES.defaut != 1 {')
r('op != AtomicRmwOp::Nand && !self.vals[result.index()].is_used {','op != AtomicRmwOp::Nand && !(self.vals[result.index()].is_used && (REGLAGES.defaut != 2 || self.vals[result.index()].uses != 0)) {')
r('''        let (start, end) = (i64::from(disp), i64::from(disp) + i64::from(size.bits() / 8));
        let mut regs = self.copied;''','''        let (start, end) = (i64::from(disp), i64::from(disp) + if REGLAGES.defaut == 3 { 1 } else { i64::from(size.bits() / 8) });
        let mut regs = self.copied;''')
r('''                self.freed_slots.push(val.slot);
            }
            if reg != NO_REG {''','''                if REGLAGES.defaut == 4 { self.free_slots.push(val.slot); } else { self.freed_slots.push(val.slot); }
            }
            if reg != NO_REG {''')
r('''                self.evict(reg);
            }
        }
        self.lock(reg);
        self.copied &= !(1 << reg);''','''                self.evict(reg);
            }
        }
        self.lock(reg);
        if REGLAGES.defaut != 5 { self.copied &= !(1 << reg); }''')
r('Shift::Shr => this.asm.zero_extend(type_size, reg, reg),','Shift::Shr if REGLAGES.defaut != 6 => this.asm.zero_extend(type_size, reg, reg),')
r('if (0..copies.len()).any(|i| is_read_later(self, i)) {','if REGLAGES.defaut != 7 && (0..copies.len()).any(|i| is_read_later(self, i)) {')
r('''                // It is read after the call, where only the stack is left.
                self.vals[func.dfg.resolve_aliases(value).index()].is_global = true;''','''                // It is read after the call, where only the stack is left.
                self.vals[func.dfg.resolve_aliases(value).index()].is_global |= REGLAGES.defaut != 8;''')
r('''        val.is_global |= val.run != run;''','''        val.is_global |= val.run != run && !(REGLAGES.defaut == 9 && val.uses > 3);''')
r('''                let reg = if self.is_free(copy) {
                copy''' if False else '''            let reg = if self.is_free(copy) {
                copy''','''            let reg = if self.is_free(copy) || REGLAGES.defaut == 10 && !is_float && { self.detach(copy); true } {
                copy''')
open(p,'w').write(s)
