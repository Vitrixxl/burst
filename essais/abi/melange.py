#!/usr/bin/env python3
"""melange.py <chaîne> [-n programmes] [-f fonctions] [-j N] [-g graine] : une crate compilée par LLVM et une par Cranelift s'appellent avec l'ABI de Rust.
Types tirés au hasard (entiers, u128, f16, f128, tuples, Option, tranches, tableaux, énumérations, vecteurs SIMD, références, structures alignées, NonZero, bool, char) : chaque valeur doit arriver intacte."""
import argparse, concurrent.futures as cf, os, random, subprocess, tempfile, shutil, sys
R = os.path.expanduser("~/.cache/rustc-rapide"); a = argparse.ArgumentParser(); a.add_argument("tc"); a.add_argument("-n", type=int, default=60); a.add_argument("-f", type=int, default=40); a.add_argument("-j", type=int, default=12); a.add_argument("-g", type=int, default=1); a.add_argument("--abi", default=""); o = a.parse_args()
S = tempfile.mkdtemp(prefix="melange-"); ENT = "u8 i8 u16 i16 u32 i32 u64 i64 usize isize".split()
class G:
    def __init__(s, g): s.r = random.Random(g); s.st = []
    def ent(s, k): b = 64 if "size" in k else int(k[1:]); v = s.r.getrandbits(b); return f"({v - (1 << b) if k[0] == 'i' and v >> (b - 1) else v}{k})"
    def ty(s, p=0):
        """(type, valeur) ; les valeurs se comparent avec =="""
        r = s.r; k = r.choice(["e"] * 8 + ["128"] * 3 + ["f"] * 3 + ["bool", "char", "nz", "f16", "f128"] + (["opt"] * 4 + ["tup"] * 4 + ["st"] * 3 + ["tab", "str", "tr", "ref", "box", "simd", "simd2", "en", "res", "opt128", "fnp"] if p < 3 else [])); k = "128" if o.abi and k in ("simd", "simd2", "f16", "f128") else k
        if k == "e": t = r.choice(ENT); return t, s.ent(t)
        if k == "128": t = r.choice(["u128", "i128"]); return t, s.ent(t)
        if k == "f": t = r.choice(["f32", "f64"]); return t, f"({r.randint(-9999, 9999)}.5{t})"
        if k == "f16": return "f16", f"({r.randint(-500, 500)}.5f16)"
        if k == "f128": return "f128", f"({r.randint(-99999, 99999)}.5f128)"
        if k == "bool": return "bool", r.choice(["true", "false"])
        if k == "char": return "char", r.choice(["'a'", "'é'", "'\\u{10ffff}'", "'漢'"])
        if k == "nz": t = r.choice(["u8", "u32", "u64", "u128"]); return f"std::num::NonZero<{t}>", f"std::num::NonZero::<{t}>::new({r.randint(1, 255)}).unwrap()"
        if k == "opt": t, v = s.ty(p + 1); return f"Option<{t}>", f"Some({v})" if r.random() < .7 else f"None::<{t}>"
        if k == "opt128": return "Option<u128>", f"Some({s.ent('u128')})" if r.random() < .7 else "None::<u128>"
        if k == "res": (t, v), (t2, v2) = s.ty(p + 1), s.ty(p + 1); return f"Result<{t}, {t2}>", f"Ok::<{t}, {t2}>({v})" if r.random() < .5 else f"Err::<{t}, {t2}>({v2})"
        if k == "tup": x = [s.ty(p + 1) for _ in range(r.choice([0, 1, 2, 2, 2, 3, 4]))]; return "(" + "".join(t + ", " for t, _ in x) + ")", "(" + "".join(v + ", " for _, v in x) + ")"
        if k == "tab": t = r.choice(ENT); n = r.choice([0, 1, 2, 3, 4, 5, 7, 8, 12, 16, 17]); return f"[{t}; {n}]", "[" + ", ".join(s.ent(t) for _ in range(n)) + "]" if n else f"[0{t}; 0]"
        if k == "str": return "&'static str", '"' + "abcé" * r.randint(0, 5) + '"'
        if k == "tr": t = r.choice(ENT); return f"&'static [{t}]", "&[" + ", ".join(s.ent(t) for _ in range(r.randint(1, 5))) + "]"
        if k == "ref": t = r.choice(ENT); return f"&'static {t}", f"&{s.ent(t)}"
        if k == "box": t, v = s.ty(p + 1); return f"Box<{t}>", f"Box::new({v})"
        if k == "fnp": n = r.randint(0, 3); return "F", f"F(f{n})"
        if k == "simd": return "V16", f"v16({[r.randint(-99, 99) for _ in range(4)]})"
        if k == "simd2": return "V32", f"v32({[r.randint(-99, 99) for _ in range(4)]})"
        if k == "en":
            n = r.choice([1, 2, 3, 5]); vs = [[s.ty(p + 2) for _ in range(r.choice([0, 1, 2]))] for _ in range(n)]; i = len(s.st); s.st.append(f"#[derive(Clone, Debug, PartialEq)] pub enum T{i} {{ " + ", ".join(f"V{j}(" + ", ".join(t for t, _ in x) + ")" for j, x in enumerate(vs)) + " }")
            j = r.randrange(n); return f"T{i}", f"T{i}::V{j}(" + ", ".join(v for _, v in vs[j]) + ")"
        x = [s.ty(p + 1) for _ in range(r.choice([1, 2, 2, 3, 5]))]; i = len(s.st); att = r.choice(["", "", "", "#[repr(C)] ", "#[repr(align(16))] ", "" if o.abi else "#[repr(align(32))] ", "#[repr(transparent)] " if len(x) == 1 else ""])
        s.st.append(f"{att}#[derive(Clone, Debug, PartialEq)] pub struct T{i}(" + ", ".join("pub " + t for t, _ in x) + ");"); return f"T{i}", f"T{i}(" + ", ".join(v for _, v in x) + ")"
def programme(g):
    s = G(g); F = []; abi = f'extern "{o.abi}" ' if o.abi else ""
    for k in range(o.f): F.append(([s.ty() for _ in range(s.r.choice([0, 1, 2, 3, 4, 5, 6, 7, 9, 12]))], s.ty(), not o.abi and s.r.random() < .15))
    tete = """#![allow(warnings)] #![feature(f16, f128)]
"""
    commun = """use std::arch::x86_64::*; pub static FAUTES: std::sync::atomic::AtomicU32 = std::sync::atomic::AtomicU32::new(0);
pub fn faute(x: String) { FAUTES.fetch_add(1, std::sync::atomic::Ordering::Relaxed); println!("{x}"); }
pub fn f0() {} pub fn f1() { faute(String::new()) } pub fn f2() { println!() } pub fn f3() { print!("a") }
#[derive(Clone, Copy, Debug)] pub struct F(pub fn()); impl PartialEq for F { fn eq(&self, o: &F) -> bool { self.0 as usize == o.0 as usize } }
#[derive(Clone, Copy, Debug)] #[repr(transparent)] pub struct W(pub __m128i);
"""
    simd = """macro_rules! v { ($n:ident, $w:ident, $t:ty, $e:ty) => { #[derive(Clone, Copy, Debug)] #[repr(transparent)] pub struct $w(pub $t); #[allow(non_snake_case)] #[inline(always)] pub fn $n(x: [$e; 4]) -> $w { $w(unsafe { std::mem::transmute(x) }) } impl PartialEq for $w { fn eq(&self, o: &$w) -> bool { unsafe { std::mem::transmute::<_, [$e; 4]>(self.0) == std::mem::transmute::<_, [$e; 4]>(o.0) } } } } }
v!(v16, V16, __m128i, i32); v!(v32, V32, __m256i, i64); """
    fix = lambda t: t
    def corps(nom, x, ret, tc):
        c = " ".join(f'if a{i} != {v} {{ faute(format!("{nom} : argument {i} ({{:?}})", a{i})) }}' for i, (t, v) in enumerate(x)); c += f' if std::panic::Location::caller().line() != LIGNE {{ faute(format!("{nom} : lieu")) }}' if False else ""
        return f"{'#[track_caller] ' if tc else ''}#[inline(never)] pub {abi}fn {nom}({', '.join(f'a{i}: {fix(t)}' for i, (t, _) in enumerate(x))}) -> {fix(ret[0])} {{ {c} {'let l = std::panic::Location::caller(); if !l.file().ends_with(\".rs\") || l.line() == 0 { faute(format!(\"' + nom + ' : lieu\")) } ' if tc else ''}{ret[1]} }}"
    def appel(f, x, ret, nom): return f'{{ let r = {f}({", ".join(v for _, v in x)}); if r != {ret[1]} {{ faute(format!("retour de {nom} : {{r:?}}")) }} }}'
    types = [fix(t) for t in s.st]; tp = lambda x, ret: f"{abi}fn({', '.join(fix(t) for t, _ in x)}) -> {fix(ret[0])}"
    B = [tete, commun, simd, *types] + [corps(f"b{k}", *f) for k, f in enumerate(F)] + [f"#[inline(never)] pub fn rappelle{k}(f: {tp(x, ret)}) {{ {appel('f', x, ret, f'm{k}')} }}" for k, (x, ret, _) in enumerate(F)]
    M = [tete, "use b::*; use std::arch::x86_64::*;"] + [corps(f"m{k}", *f) for k, f in enumerate(F)]
    M.append("fn main() { " + "\n".join(appel(f"b{k}", x, ret, f"b{k}") + f" rappelle{k}(m{k});" for k, (x, ret, _) in enumerate(F)) + " std::process::exit((FAUTES.load(std::sync::atomic::Ordering::Relaxed) != 0) as i32) }")
    return "\n".join(B), "\n".join(M)
def un(g):
    d = f"{S}/{g}"; os.makedirs(d); B, M = programme(g); open(d + "/b.rs", "w").write(B); open(d + "/m.rs", "w").write(M); e = {**os.environ, "RUSTC_BOOTSTRAP": "1"}; inverse = g % 2; rc = f"{R}/tc/{o.tc}/bin/rustc"
    for x, llvm in ((["--crate-type=rlib", "b.rs"], not inverse), (["--extern", "b=libb.rlib", "m.rs"], inverse)):
        q = subprocess.run([rc, "--edition=2024", "-g", *x], cwd=d, env={**e, **({"RUSTC_DEV_BACKEND": "llvm"} if llvm else {})}, capture_output=True, text=True)
        if q.returncode: i = q.stderr.find("error"); return g, "construction : " + q.stderr[max(i, 0):max(i, 0) + 400]
    CLIF.append("cranelift" in subprocess.run(["readelf", "-p", ".comment", d + "/m"], capture_output=True, text=True).stdout.lower())
    try: q = subprocess.run([d + "/m"], capture_output=True, text=True, timeout=30, errors="replace")
    except subprocess.TimeoutExpired: return g, "bloqué"
    shutil.rmtree(d) if q.returncode == 0 else None
    return g, "" if q.returncode == 0 else f"code {q.returncode} : " + " | ".join(q.stdout.splitlines()[:4]) + q.stderr[:200]
n = 0; CLIF = []
with cf.ThreadPoolExecutor(o.j) as x:
    for g, r in x.map(un, range(o.g, o.g + o.n)):
        if r: n += 1; print(f"  graine {g} : {r}") if n <= 12 else None
print(f"{o.tc} {o.abi} : {o.n} programmes, {o.n * o.f * 2} fonctions, {sum(CLIF)} avec les deux moteurs, {n} en échec", "" if not n else S); shutil.rmtree(S) if not n else None; sys.exit(bool(n))
