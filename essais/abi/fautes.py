#!/usr/bin/env python3
"""fautes.py <direct/mod.rs> [liste] : deux choses dans une copie du générateur, pour éprouver les essais et lui. Jamais commité.
CD_FAUTE=n : une vraie faute, que les essais doivent voir. La liste des fautes va dans le fichier donné.
CD_TORTURE=froid=40,ordre=50,regs=30,peu=1,sauve=20,poison=60,haut=60,pilep=80,pile=1,oublie=20,graine=3 : rien de faux, mais tout ce qui est permis arrive. Blocs rendus froids, ordre des blocs, registres au hasard ou un seul,
valeurs renvoyées sur la pile, et tout ce que le générateur croit mort est écrasé entre deux instructions (registres libres, haut des petits entiers, cases libres). Un programme juste doit le rester. Idée et réglages : la relecture de code-dev."""
import os, sys
p=sys.argv[1]; s=open(p).read()
def r(a,b,n=1):
    global s
    assert s.count(a)>=1,a; s=s.replace(a,b,n)
s=s.replace("impl DirectCompiler {","fn faute(n: u32) -> bool {\n    static F: std::sync::LazyLock<u32> = std::sync::LazyLock::new(|| std::env::var(\"CD_FAUTE\").map_or(0, |n| n.parse().unwrap()));\n    *F == n\n}\n\nimpl DirectCompiler {",1)
L=["rien"]
def f(nom): L.append(nom); return len(L)-1
n=f("claim garde la copie"); r("        self.lock(reg);\n        self.copied &= !(1 << reg);\n    }","        self.lock(reg);\n        if !faute(%d) {\n            self.copied &= !(1 << reg);\n        }\n    }"%n)
n=f("alloc garde la copie, registre libre"); r("            self.lock(reg);\n            self.copied &= !(1 << reg);\n            return reg;","            self.lock(reg);\n            if !faute(%d) {\n                self.copied &= !(1 << reg);\n            }\n            return reg;"%n)
n=f("alloc garde la copie, registre pris"); r("        self.lock(chosen);\n        self.copied &= !(1 << chosen);","        self.lock(chosen);\n        if !faute(%d) {\n            self.copied &= !(1 << chosen);\n        }"%n)
n=f("define garde la copie"); r("    fn define(&mut self, value: Value, reg: Reg) {\n        self.copied &= !(1 << reg);","    fn define(&mut self, value: Value, reg: Reg) {\n        if !faute(%d) {\n            self.copied &= !(1 << reg);\n        }"%n)
n=f("une écriture on ne sait où n'oublie rien"); r("        let Some((disp, size)) = frame else {\n            self.copied = 0;","        let Some((disp, size)) = frame else {\n            if !faute(%d) {\n                self.copied = 0;\n            }"%n)
n=f("une écriture à cheval n'oublie rien"); r("            if i64::from(disp) < end && start < i64::from(disp) + i64::from(size.bits() / 8) {","            if if faute(%d) { i64::from(disp) == start } else { i64::from(disp) < end && start < i64::from(disp) + i64::from(size.bits() / 8) } {"%n)
n=f("les copies passent les appels"); r("    fn forget_registers(&mut self) {\n        self.copied = 0;","    fn forget_registers(&mut self) {\n        if !faute(%d) {\n            self.copied = 0;\n        }"%n)
n=f("valeur partagée sans regarder qui suit"); r("        args.iter().any(|&arg| func.dfg.resolve_aliases(arg) == result).then_some(next)","        (faute(%d) || args.iter().any(|&arg| func.dfg.resolve_aliases(arg) == result)).then_some(next)"%n)
n=f("registre partagé pas réservé"); r("                    Some((Rm::Reg(reg), _)) => self.lock(reg),","                    Some((Rm::Reg(reg), _)) => if !faute(%d) { self.lock(reg) },"%n)
n=f("copie d'une autre largeur"); r("            if (self.copies[reg as usize].0, self.copies[reg as usize].1) == (mem.disp, size) {","            if self.copies[reg as usize].0 == mem.disp && (faute(%d) || self.copies[reg as usize].1 == size) {"%n)
n=f("copie toujours dite étendue"); r("                self.vals[result.index()].is_extended = self.copies[copy as usize].2;","                self.vals[result.index()].is_extended = faute(%d) || self.copies[copy as usize].2;"%n)
n=f("copie toujours dite étendue, sans partage"); r("            let is_extended = self.copies[copy as usize].2;","            let is_extended = faute(%d) || self.copies[copy as usize].2;"%n)
n=f("cl écrit sans prévenir"); r("        if amount != RCX || has_to_mask {\n            self.claim(RCX);\n        }","        if (amount != RCX || has_to_mask) && !faute(%d) {\n            self.claim(RCX);\n        }"%n)
n=f("la division écrit rdx sans prévenir"); r("        self.take_into_rax(func, x);\n        self.claim(RDX);\n        if type_size","        self.take_into_rax(func, x);\n        if !faute(%d) {\n            self.claim(RDX);\n        }\n        if type_size"%n)
n=f("la multiplication longue écrit rdx sans prévenir"); r("            if size != Size::B1 {\n                self.claim(RDX);","            if size != Size::B1 && !faute(%d) {\n                self.claim(RDX);"%n)
n=f("lecture en mémoire après une écriture"); r("            _ => false,\n        }\n    }\n\n    /// Same as `can_fold`, for a value","            _ => faute(%d),\n        }\n    }\n\n    /// Same as `can_fold`, for a value"%n)
n=f("valeurs pas sauvées avant un appel"); r("            if self.vals[value.index()].uses != 0 {\n                self.write_back(value);","            if self.vals[value.index()].uses != 0 && !(faute(%d) && reg == RBX as u32) {\n                self.write_back(value);"%n if "RBX" in s else "            if self.vals[value.index()].uses != 0 && !(faute(%d) && reg == 9) {\n                self.write_back(value);"%n)
n=f("copie d'une moitié de 128 bits après écriture"); r("                    self.memory_changes(known_bytes(mem, Size::B8));","                    if !faute(%d) {\n                        self.memory_changes(known_bytes(mem, Size::B8));\n                    }"%n)
n=f("opération atomique qui n'oublie rien"); r("        let size = self.vals[result.index()].size;\n        self.memory_changes(None);\n        match op {","        let size = self.vals[result.index()].size;\n        if !faute(%d) {\n            self.memory_changes(None);\n        }\n        match op {"%n)
n=f("les arguments d'un bloc se marchent dessus"); r("                .any(|&(_, arg)| arg == copies[i].0 && this.vals[arg.index()].reg == NO_REG)","                .any(|&(_, arg)| !faute(%d) && arg == copies[i].0 && this.vals[arg.index()].reg == NO_REG)"%n)
# Ce qui reste à lire n'est pas tout ce qui lit, quand un bloc froid est émis après les autres
n=f("condition laissée dans les drapeaux, lue plus loin"); r("        if val.uses != 1 || val.is_global {\n            return false;\n        }\n        // What comes in between","        if val.uses != 1 || val.is_global && !faute(%d) {\n            return false;\n        }\n        // What comes in between"%n); PROCHES=n
n=f("résultat d'une opération atomique lu plus loin"); r("op != AtomicRmwOp::Nand && !self.vals[result.index()].is_used {","op != AtomicRmwOp::Nand && (!self.vals[result.index()].is_used || faute(%d) && self.vals[result.index()].uses == 0) {"%n)
n=f("valeur partagée, lue plus loin"); r("        let val = &self.vals[result.index()];\n        if val.uses != 1 || val.is_global {\n            return None;","        let val = &self.vals[result.index()];\n        if val.uses != 1 || val.is_global && !faute(%d) {\n            return None;"%n)
n=f("puissance de deux, lue plus loin"); r("            if val.uses != 1 || val.is_global {\n                return false;","            if val.uses != 1 || val.is_global && !faute(%d) {\n                return false;"%n)
n=f("comparaison de constantes, lue plus loin"); r("            } else if self.vals[result.index()].is_global {","            } else if self.vals[result.index()].is_global && !faute(%d) {"%n)
r("        assert!(!is_global, \"other","        assert!(!is_global || (%d..=%d).any(faute), \"other"%(PROCHES,n))
# La torture
r("fn faute(n: u32) -> bool {","""/// Ce qui est bousculé, en pour cent ou en nombre.
#[derive(Default)]
struct Torture { froid: u64, ordre: u64, regs: u64, peu: u64, sauve: u64, poison: u64, haut: u64, pilep: u64, pile: u64, oublie: u64, graine: u64 }
static TORTURE: std::sync::LazyLock<Torture> = std::sync::LazyLock::new(|| {
    let texte = std::env::var("CD_TORTURE").unwrap_or_default();
    let lit = |nom: &str| texte.split(',').find_map(|x| x.strip_prefix(nom)?.strip_prefix('=')?.parse().ok()).unwrap_or(0);
    Torture { froid: lit("froid"), ordre: lit("ordre"), regs: lit("regs"), peu: lit("peu"), sauve: lit("sauve"), poison: lit("poison"), haut: lit("haut"), pilep: lit("pilep"), pile: lit("pile"), oublie: lit("oublie"), graine: lit("graine") }
});
fn melange(x: u64) -> u64 {
    let x = (x ^ x >> 30).wrapping_mul(0xbf58_476d_1ce4_e5b9);
    let x = (x ^ x >> 27).wrapping_mul(0x94d0_49bb_1331_11eb);
    x ^ x >> 31
}

fn faute(n: u32) -> bool {""")
r("    has_pairs: bool,\n    /// An instruction","    has_pairs: bool,\n    alea: std::cell::Cell<u64>,\n    /// An instruction"); r("            has_pairs: false,\n","            has_pairs: false,\n            alea: Default::default(),\n")
r("        self.scan(func)?;\n\n        self.asm.clear","        self.alea.set(melange(TORTURE.graine << 40 ^ (func.dfg.num_values() as u64) << 20 ^ func.dfg.num_insts() as u64));\n        self.scan(func)?;\n\n        self.asm.clear")
r("        let is_cold = |block: &Block| func.layout.is_cold(*block);","        let graine = self.alea.get();\n        let is_cold = |block: &Block| func.layout.is_cold(*block) || *block != entry && melange(graine ^ u64::from(block.as_u32()) << 8) % 100 < TORTURE.froid;")
r("        let mut previous: Option<Block> = None;\n        for &block in &self.order {","""        if self.tire(TORTURE.ordre) {
            for i in (2..self.order.len()).rev() { self.tire(1); let j = 1 + (self.alea.get() >> 16) as usize % i; self.order.swap(i, j); }
        }
        let mut previous: Option<Block> = None;
        for &block in &self.order {""")
r("    /// An unused register, for a value or for the current instruction.\n    fn alloc(&mut self, regs: u32) -> Reg {\n","""    fn tire(&self, pour_cent: u64) -> bool {
        if pour_cent == 0 { return false; }
        self.alea.set(melange(self.alea.get().wrapping_add(0x9e37_79b9_7f4a_7c15)));
        (self.alea.get() >> 8) % 100 < pour_cent
    }

    /// Entre deux instructions : ce qui est censé être mort est écrasé, ce qui est censé se retrouver est retiré. Seulement des `mov` et des `lea`, à cause des drapeaux.
    fn bouscule(&mut self) {
        let t = &*TORTURE;
        // Une valeur partagée, et l'adresse d'une lecture laissée à l'instruction suivante, sont dans des registres réservés.
        if t.sauve != 0 { for reg in 0..31u8 { if !self.is_free(reg) && self.locked & 1 << reg == 0 && self.tire(t.sauve) { self.evict(reg); } } }
        if self.tire(t.oublie) { self.copied = 0; }
        const ORDURE: i64 = 0x5a5a_5a5a_a5a5_a5a5u64 as i64;
        if self.tire(t.pilep) { for i in 0..self.free_slots.len() { let slot = self.free_slots[i]; self.uses_frame = true; self.asm.store_i(Size::B8, Mem::new(RBP, slot), 0x5a5a_5a5a); } }
        for reg in 0..11u8 {
            if INT_REGS & 1 << reg == 0 { continue; }
            if self.is_free(reg) {
                if self.copied & 1 << reg == 0 && self.locked & 1 << reg == 0 && self.tire(t.poison) { self.asm.mov_ri(reg, ORDURE ^ i64::from(reg)); }
            } else if self.locked & 1 << reg == 0 && self.tire(t.haut) {
                let val = self.vals[self.regs[reg as usize] as usize];
                // Un registre dont le contenu est aussi dans une case dit lui aussi s'il est étendu.
                let copie = self.copied & 1 << reg != 0 && self.copies[reg as usize].2;
                if val.size != Size::B8 && !val.is_extended && !copie { self.asm.mov_ri(R11, ORDURE << val.size.bits()); self.asm.lea_sum(Size::B8, reg, reg, R11); }
            }
        }
        if t.poison != 0 {
            self.asm.mov_ri(R11, ORDURE); self.asm.gpr_to_xmm(true, XMM15, R11);
            for reg in 16..31u8 { if self.is_free(reg) && self.copied & 1 << reg == 0 && self.locked & 1 << reg == 0 && self.tire(t.poison / 4) { self.asm.gpr_to_xmm(true, reg, R11); } }
        }
    }

    /// An unused register, for a value or for the current instruction.
    fn alloc(&mut self, regs: u32) -> Reg {
        if TORTURE.peu != 0 || self.tire(TORTURE.regs) {
            let possibles = regs & !self.locked;
            let n = if TORTURE.peu != 0 { 0 } else { (self.alea.get() >> 32) as u32 % possibles.count_ones().max(1) };
            if let Some(reg) = (0..32u8).filter(|reg| possibles & 1 << reg != 0).nth(n as usize) {
                if !self.is_free(reg) { self.evict(reg); }
                self.lock(reg);
                self.copied &= !(1 << reg);
                return reg;
            }
        }
""")
r("    fn hint_of(&self, value: Value) -> Option<Reg> {\n","    fn hint_of(&self, value: Value) -> Option<Reg> {\n        if self.tire(TORTURE.regs) { return None; }\n")
r("            if free != 0 && reg < 16 && !self.vals[value.index()].is_clean() {","            if free != 0 && reg < 16 && !self.vals[value.index()].is_clean() && !self.tire(TORTURE.regs) {")
i=s.index("                self.free_slots.append(&mut self.freed_slots);\n                self.set_srcloc(func.srcloc(inst), self.asm.pos());"); a="                self.free_slots.append(&mut self.freed_slots);\n                self.set_srcloc(func.srcloc(inst), self.asm.pos());\n"
r(a,a.replace("                self.set_srcloc","                if TORTURE.pile == 1 { self.free_slots.clear(); }\n                self.set_srcloc")+"                self.bouscule();\n")
open(p,"w").write(s.replace("fn faute(n: u32) -> bool {","pub(crate) fn faute(n: u32) -> bool {"))
# Les valeurs d'un ou deux nombres, que vise enveloppes.py
d=os.path.dirname(os.path.dirname(p)); M=len(L)
p=d+"/value_and_place.rs"; s=open(p).read()
n=f("le second nombre pris pour le premier"); r("if offset == second => Part::Second,","if offset == second => if crate::direct::faute(%d) { Part::First } else { Part::Second },"%n)
n=f("une place qui n'a que le premier des deux"); r("                (_, inner) => inner,","                (_, CPlaceInner::VarPair(_, var1, _, _)) if crate::direct::faute(%d) => CPlaceInner::Var(local, var1),\n                (_, inner) => inner,"%n)
n=f("deux nombres d'autres tailles après une transmutation")
i=s.index("                    ) if b_offset == second"); j=s.index("=>",i); s=s[:i]+"                    ) if crate::direct::faute(%d) || (b_offset == second && fx.bcx.func.dfg.value_type(val1).bytes() == var1.ty.bytes() && fx.bcx.func.dfg.value_type(val2).bytes() == var2.ty.bytes()) "%n+s[j:]
open(p,"w").write(s)
p=d+"/constant.rs"; s=open(p).read()
n=f("constante : le second nombre lu à la place du premier"); r("Some((read(b, offset + b_offset)?, b))","Some((read(b, if crate::direct::faute(%d) && b.size(&fx.tcx) == a.size(&fx.tcx) { offset } else { offset + b_offset })?, b))"%n)
n=f("constante : la moitié d'un u128"); r("let msb = fx.bcx.ins().iconst(types::I64, (bits >> 64) as u64 as i64);","let msb = fx.bcx.ins().iconst(types::I64, if crate::direct::faute(%d) { 0 } else { (bits >> 64) as u64 as i64 });"%n)
open(p,"w").write(s)
if len(sys.argv)>2: open(sys.argv[2],"w").write("\n".join(L)+"\n")
print(len(L)-1,"fautes, celles d'enveloppes.py à partir de",M)
