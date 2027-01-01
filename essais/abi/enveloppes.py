#!/usr/bin/env python3
"""enveloppes.py <chaîne> [-n programmes] [-f fonctions] [-j N] [-g graine] : les types faits d'un ou deux nombres, que le code de développement garde en registre.
Structures, n-uplets, Option, Result, énumérations avec ou sans place libre, unions, NonZero, pointeurs, caractères, flottants, emboîtés au hasard : construits, filtrés, lus et écrits champ par champ,
échangés dans des boucles, constants, transmutés, à moitié initialisés, passés et rendus, modifiés par une référence, vus par un Drop quand un appel panique. Même résultat exigé de LLVM, du générateur en une passe et de Cranelift seul."""
import argparse, concurrent.futures as cf, os, random, re, shutil, subprocess, sys, tempfile
R = os.path.expanduser("~/.cache/rustc-rapide"); a = argparse.ArgumentParser(); a.add_argument("tc"); a.add_argument("-n", type=int, default=20); a.add_argument("-j", type=int, default=4); a.add_argument("-g", type=int, default=1); a.add_argument("-f", type=int, default=60); a.add_argument("--garde", action="store_true"); a.add_argument("--ref", default="", help="chaîne de référence pour LLVM, la même par défaut"); o = a.parse_args(); S = tempfile.mkdtemp(prefix="enveloppes-")
ENT = "u8 i8 u16 i16 u32 i32 u64 i64 usize isize".split(); BASE = ENT * 3 + "bool bool char f32 f64 u128 i128 NZ8 NZ16 NZ32 NZ64 NN P RS SL ORD FN".split()
TY = {"NZ8": "std::num::NonZeroU8", "NZ16": "std::num::NonZeroU16", "NZ32": "std::num::NonZeroI32", "NZ64": "std::num::NonZeroUsize", "NN": "std::ptr::NonNull<u32>", "P": "*const u8", "RS": "&'static u32", "SL": "&'static [u16]", "ORD": "std::cmp::Ordering", "FN": "fn(u32) -> u32"}
bits = lambda t: 64 if "size" in t else int(t[1:])
class G:
    def __init__(s, g): s.r = random.Random(g); s.defs = []; s.noms = {}; s.types = []; s.n = 0
    def rust(s, t):
        k = t[0]
        if k == "b": return TY.get(t[1], t[1])
        if k == "t": return "(" + "".join(s.rust(x) + ", " for x in t[1]) + ")"
        if k == "o": return f"Option<{s.rust(t[1])}>"
        if k == "r": return f"Result<{s.rust(t[1])}, {s.rust(t[2])}>"
        if k == "c": return f"std::ops::ControlFlow<{s.rust(t[1])}, {s.rust(t[2])}>"
        if k == "never": return "std::convert::Infallible"
        return t[1]
    def type(s, p=0):
        r = s.r; c = r.random()
        if p > 2 or c < .30: return ("b", r.choice(BASE))
        if c < .36: return ("t", [])
        if c < .50: return ("o", s.type(p + 1))
        if c < .60: return ("t", [s.type(p + 1) for _ in range(r.choice([1, 2, 2, 3]))])
        if c < .68: return ("r", s.type(p + 1), s.type(p + 1) if r.random() < .85 else ("never",))
        if c < .71: return ("c", s.type(p + 1), s.type(p + 1))
        if s.types and r.random() < .5: return r.choice(s.types)
        s.n += 1; n = f"T{s.n}"; d = r.random(); der = "#[derive(Clone, Copy)]"
        if d < .55:
            ch = [s.type(p + 1) for _ in range(r.choice([1, 1, 2, 2, 2, 3]))]; rep = r.choice(["", "", "", "#[repr(C)]", "#[repr(packed)]"] + (["#[repr(transparent)]"] if sum(x != ("t", []) for x in ch) == 1 and len([x for x in ch if x == ("t", [])]) == len(ch) - 1 else [])); t = ("s", n, ch)
            s.defs.append(f"{der} {rep} struct {n}({', '.join(s.rust(x) for x in ch)}); impl V for {n} {{ fn tire(r: &mut R) -> Self {{ {n}({', '.join('V::tire(r)' for _ in ch)}) }} fn h(self) -> u64 {{ let mut h = 3u64; " + " ".join(f"let x = self.{i}; h = mele(h, x.h());" for i in range(len(ch))) + " h } }")
        elif d < .62:
            b = r.choice(ENT); t = ("u", n, [("b", b), ("b", r.choice([x for x in ENT if bits(x) == bits(b)]))]); s.defs.append(f"{der} union {n} {{ f0: {b}, f1: {t[2][1][1]}, z: () }} impl V for {n} {{ fn tire(r: &mut R) -> Self {{ {n} {{ f0: V::tire(r) }} }} fn h(self) -> u64 {{ unsafe {{ self.f0 }}.h() }} }}")
        else:
            nb = r.choice([1, 2, 2, 3, 3, 5]); simple = r.random() < .3; vs = [[] if simple or r.random() < .35 else [s.type(p + 1) for _ in range(r.choice([1, 1, 1, 2]))] for _ in range(nb)]; rep = r.choice(["", "", "#[repr(u8)]", "#[repr(i16)]", "#[repr(u64)]"]); t = ("e", n, vs)
            s.defs.append(f"{der} {rep} enum {n} {{ {', '.join(f'V{i}' + (('(' + ', '.join(s.rust(x) for x in v) + ')') if v else '') for i, v in enumerate(vs))} }} impl V for {n} {{ fn tire(r: &mut R) -> Self {{ match r.suivant() % {nb} {{ " + " ".join(f"{i} => {n}::V{i}{('(' + ', '.join('V::tire(r)' for _ in v) + ')') if v else ''}," for i, v in enumerate(vs)) + f" _ => unreachable!() }} }} fn h(self) -> u64 {{ match self {{ " + " ".join(f"{n}::V{i}{('(' + ', '.join(f'x{k}' for k in range(len(v))) + ')') if v else ''} => " + "{ let h = %d; %s h }" % (i + 7, " ".join(f"let h = mele(h, x{k}.h());" for k in range(len(v)))) + "," for i, v in enumerate(vs)) + " } } }")
        s.types.append(t); return t
    def lit(s, t):
        r = s.r; k = t[0]
        if k == "b":
            n = t[1]
            if n in ENT or "128" in n: b = bits(n); v = r.choice([0, 1, 5, (1 << (b - 1)) - 1, 1 << (b - 2), r.getrandbits(b - 1)]); return f"{v}{n}"
            return {"bool": r.choice(["true", "false"]), "char": r.choice(["'a'", "'é'", "'\\u{10FFFF}'", "'\\0'"]), "f32": r.choice(["1.5f32", "-0.0f32", "f32::MAX"]), "f64": r.choice(["-2.25f64", "0.0f64", "f64::MIN_POSITIVE"]), "NZ8": "const { std::num::NonZeroU8::new(200).unwrap() }", "NZ16": "std::num::NonZeroU16::MIN", "NZ32": "std::num::NonZeroI32::MAX", "NZ64": "std::num::NonZeroUsize::MAX",
                    "NN": "std::ptr::NonNull::<u32>::dangling()", "P": "std::ptr::null::<u8>()", "RS": "&77u32", "SL": "&[1u16, 2, 3]", "ORD": "std::cmp::Ordering::" + r.choice(["Less", "Equal", "Greater"]), "FN": "(double as fn(u32) -> u32)"}[n]
        return s.fait(t, s.lit)
    def fait(s, t, f):
        """Construit une valeur à partir de ses morceaux."""
        r = s.r; k = t[0]
        if k == "t": return "(" + "".join(f(x) + ", " for x in t[1]) + ")"
        if k == "o": return f"Some({f(t[1])})" if r.random() < .7 else f"None::<{s.rust(t[1])}>"
        if k in "rc" and len(t) == 3: g = t[2] == ("never",) or r.random() < .6; n = {"r": ("Ok", "Err"), "c": ("std::ops::ControlFlow::Break", "std::ops::ControlFlow::Continue")}[k]; return f"{n[0]}::<{s.rust(t[1])}, {s.rust(t[2])}>({f(t[1])})" if g else f"{n[1]}::<{s.rust(t[1])}, {s.rust(t[2])}>({f(t[2])})"
        if k == "s": return f"{t[1]}({', '.join(f(x) for x in t[2])})"
        if k == "u": i = r.randrange(2); return f"{t[1]} {{ f{i}: {f(t[2][i])} }}"
        if k == "e": i = r.randrange(len(t[2])); return f"{t[1]}::V{i}" + (("(" + ", ".join(f(x) for x in t[2][i]) + ")") if t[2][i] else "")
        return s.lit(t)
    def motif(s, t):
        """Un motif qui filtre, et ce qu'il donne : [(nom, type)]."""
        s.n += 1; n = s.n; k = t[0]
        if k == "o": return f"Some(x{n})", [(f"x{n}", t[1])]
        if k == "r": return (f"Ok(x{n})", [(f"x{n}", t[1])]) if t[2] == ("never",) or s.r.random() < .6 else (f"Err(x{n})", [(f"x{n}", t[2])])
        if k == "c": return (f"std::ops::ControlFlow::Break(x{n})", [(f"x{n}", t[1])]) if s.r.random() < .6 else (f"std::ops::ControlFlow::Continue(x{n})", [(f"x{n}", t[2])])
        if k == "e": i = s.r.randrange(len(t[2])); v = t[2][i]; return f"{t[1]}::V{i}" + (("(" + ", ".join(f"x{n}_{j}" for j in range(len(v))) + ")") if v else ""), [(f"x{n}_{j}", x) for j, x in enumerate(v)]
        if k == "t" and t[1]: return "(" + "".join(f"x{n}_{j}, " for j in range(len(t[1]))) + ")", [(f"x{n}_{j}", x) for j, x in enumerate(t[1])]
        return None, []
    def champs(s, v):
        """Tout ce qu'on atteint par des champs depuis une variable."""
        L = [v]; i = 0
        while i < len(L):
            n, t = L[i]; i += 1
            if t[0] == "t": L += [(f"{n}.{j}", x) for j, x in enumerate(t[1])]
            if t[0] == "s": L += [(f"{n}.{j}", x) for j, x in enumerate(t[2])]
            if t[0] == "u": L += [(f"{n}.f{j}", x) for j, x in enumerate(t[2])]
        return L
    def lieux(s): return [c for v in s.v for c in s.champs(v)]
    def cond(s, p):
        r = s.r; L = [c for c in s.lieux() if c[1] in (("b", "bool"),)]; c = r.random()
        if s.c and r.random() < .3: return r.choice(s.c)
        if L and c < .3: return r.choice(L)[0]
        F = [(n, t) for n, t in s.lieux() if t[0] in "orce" and len(t) > 1]
        if F and c < .7:
            n, t = r.choice(F); m, x = s.motif(t)
            if m: return f"matches!({n}, {re.sub(r'x[0-9_]+', '_', m)})"
        t = ("b", r.choice(ENT)); return f"({s.e(t, p + 1)} {r.choice(['<', '==', '>='])} {s.e(t, p + 1)})"
    def e(s, t, p=0):
        r = s.r; c = r.random(); L = [n for n, u in s.lieux() if u == t]
        if L and c < (.45 if p < 3 else .9): return r.choice(L)
        if p > 3: return s.lit(t)
        if c < .55: return s.lit(t) if r.random() < .5 else f"const {{ {s.lit(t)} }}"
        if c < .75 and t[0] != "b": return s.fait(t, lambda x: s.e(x, p + 1))
        if c < .82: return f"(if {s.cond(p + 1)} {{ {s.e(t, p + 1)} }} else {{ {s.e(t, p + 1)} }})"
        if c < .92:
            F = [(n, u) for n, u in s.lieux() if u[0] in "orcet" and len(u) > 1]
            if F:
                n, u = r.choice(F); m, x = s.motif(u)
                if m: garde = list(s.v); s.v += x; d = s.e(t, p + 1); s.v = garde; return f"(match {n} {{ {m} => {d}, #[allow(unreachable_patterns)] _ => {s.e(t, p + 1)} }})"
        if t[0] == "b" and t[1] in ENT:
            x = r.choice(ENT); q = s.e(t, p + 1)
            return r.choice([f"{q}.wrapping_{r.choice(['add', 'sub', 'mul'])}({s.e(t, p + 1)})", f"({q} ^ {s.e(t, p + 1)})", f"({s.e(('b', x), p + 1)} as {t[1]})"])
        if s.appels and c < .97: return f"id({s.e(t, p + 1)})"
        return s.fait(t, lambda x: s.e(x, p + 1)) if t[0] != "b" else s.lit(t)
    def bloc(s, d, k):
        r = s.r; L = []; garde = list(s.v); conds = list(s.c)
        for _ in range(k):
            if s.froid and r.random() < .25: L.append("gele(1);")
            if r.random() < .25:  # une condition nommée, testée ou non, relue plus loin
                s.n += 1; n = s.n; L.append(f"let c{n}: bool = {s.cond(1)};"); s.c.append(f"c{n}")
                if r.random() < .7: L.append(f"if c{n} {{ {r.choice(['gele(2);', ''])}\n{s.bloc(d + 1, r.randint(0, 2)) if d < 2 else ''}\n}}")
            s.n += 1; n = s.n; c = r.random(); t = s.type(1); m = [(x, u) for x, u in s.lieux() if x[0] == "v"]
            if c < .30 or not m: L.append(f"let mut v{n}: {s.rust(t)} = {s.e(t)};"); s.v.append((f"v{n}", t))
            elif c < .55: x, u = r.choice(m); L.append(f"{x} = {s.e(u)};")
            elif c < .62:
                x, u = r.choice([v for v in s.v if v[0][0] == "v"]); y = [a for a, b in s.v if b == u and a[0] == "v" and a != x]
                if y and r.random() < .6: L.append(f"let e{n} = {x}; {x} = {y[0]}; {y[0]} = e{n};"); continue
                L.append(f"std::mem::swap(&mut {x}, &mut {y[0]});" if y and r.random() < .5 else f"{{ let p = &raw mut {x}; *p = {s.e(u)}; }}")
            elif c < .68: L.append(f"let v{n}: {s.rust(t)}; if {s.cond(1)} {{ v{n} = {s.e(t)}; }} else {{ v{n} = {s.e(t)}; }} let mut v{n} = v{n};"); s.v.append((f"v{n}", t))
            elif c < .74:
                x, u = r.choice(m); b = s.r.choice([("b", q) for q in ENT]); w = {8: ["u8", "i8"], 16: ["u16", "i16"], 32: ["u32", "i32", "f32", "(u16, u16)", "Option<std::num::NonZeroU32>"], 64: ["u64", "i64", "f64", "usize", "*const u8", "(u32, u32)", "(u32, (u16, u16))", "Option<&'static u8>"]}; q = bits(b[1]); z = r.choice([y for y in w[q] if y not in ("Option<&'static u8>",)])
                L.append(f"let mut v{n}: {b[1]} = {{ let y: {z} = std::mem::transmute({s.e(b)}); std::mem::transmute(y) }};"); s.v.append((f"v{n}", b))
            elif c < .77:  # un couple vu comme un autre, dont le second nombre est plus large et à moitié initialisé, puis l'inverse
                x, y, z = r.choice([("u32", "u8", "u32"), ("u32", "u16", "u32"), ("u64", "u8", "u64"), ("u64", "u32", "u64"), ("u16", "u8", "u16")])
                L.append(f"let c{n}: ({x}, std::mem::MaybeUninit<{z}>) = std::mem::transmute(({s.e(('b', x))}, {s.e(('b', y))})); let d{n} = {'id(c%d)' % n if s.appels else 'c%d' % n}; let mut v{n}: ({x}, {y}) = std::mem::transmute(d{n}); h = mele(h, d{n}.0.h());"); s.v.append((f"v{n}", ("t", [("b", x), ("b", y)])))
            elif c < .84 and d < 2: L.append(f"if {s.cond(0)} {{\n{s.bloc(d + 1, r.randint(1, 3))}\n}} else {{\n{s.bloc(d + 1, r.randint(0, 2))}\n}}")
            elif c < .93 and d < 2: L.append(f"let mut i{n} = 0u8; while i{n} < {r.randint(1, 4)} {{ i{n} += 1;\n{s.bloc(d + 1, r.randint(1, 3))}\n}}")
            elif s.appels: x, u = r.choice(s.v); L.append(f"let _g{n} = Garde({x}); {r.choice([f'boum({s.cond(1)});', '', ''])}")
        if d:
            for x, _ in [v for v in s.v if v not in garde][-3:]: L.append(f"h = mele(h, {x}.h());")
        for x in (s.c[len(conds):] if d else s.c): L.append(f"h = mele(h, {x} as u64);")
        s.v = garde if d else s.v; s.c = conds; return "\n".join(L)
    def fonction(s, i):
        r = s.r; s.c = []; s.froid = r.random() < .5; s.appels = r.random() < .5; s.v = [(f"a{k}", s.type()) for k in range(r.choice([1, 2, 3, 4]))]; par = list(s.v); ret = s.type() if r.random() < .5 else ("b", "u64")
        corps = s.bloc(0, r.choice([2, 3, 5, 8])); fin = "\n".join(f"h = mele(h, {x}.h());" for x, _ in s.v); res = s.e(ret)
        return f"#[inline(never)] fn g{i}(h: &mut u64, {', '.join(f'mut {n}: {s.rust(t)}' for n, t in par)}) -> {s.rust(ret)} {{ unsafe {{ let h_ = h; let mut h = *h_;\n{corps}\n{fin}\n*h_ = h; {res} }} }}", f"    passe(\"g{i}\", |r, h| {{ let x = g{i}(h, {', '.join('V::tire(r)' for _ in par)}); x.h() }});"
def programme(g):
    s = G(g); fs = [s.fonction(i) for i in range(o.f)]
    I = "\n".join(f"impl V for {t} {{ fn tire(r: &mut R) -> Self {{ const B: [{t}; 8] = [0, 1, 2, {t}::MAX, {t}::MIN, {t}::MAX - 1, {t}::MAX / 2, 128]; let x = r.suivant(); if x & 3 == 0 {{ B[(x >> 8) as usize % 8] }} else {{ (x ^ x >> 23) as {t} }} }} fn h(self) -> u64 {{ self as u64 ^ {'(self >> 64) as u64' if '128' in t else '0'} }} }}" for t in ENT + ["u128", "i128"]).replace("i8::MAX / 2, 128]", "i8::MAX / 2, 64]").replace("const B: [i8; 8] = [0, 1, 2, i8::MAX, i8::MIN, i8::MAX - 1, i8::MAX / 2, 128]", "const B: [i8; 8] = [0, 1, 2, i8::MAX, i8::MIN, i8::MAX - 1, i8::MAX / 2, 64]")
    return """#![allow(warnings)]
pub struct R(u64); impl R { #[inline(never)] fn suivant(&mut self) -> u64 { self.0 = self.0.wrapping_mul(0x5851F42D4C957F2D).wrapping_add(0x14057B7EF767814F); self.0 ^ self.0 >> 29 } }
pub trait V: Copy { fn tire(r: &mut R) -> Self; fn h(self) -> u64; }
#[inline(never)] fn mele(h: u64, x: u64) -> u64 { (h.rotate_left(7) ^ x).wrapping_mul(0x9E3779B97F4A7C15).wrapping_add(11) }
fn double(x: u32) -> u32 { x.wrapping_mul(2) } fn triple(x: u32) -> u32 { x.wrapping_mul(3) }
static N: [u32; 4] = [5, 6, 7, 8]; static M: [u16; 9] = [1, 2, 3, 4, 5, 6, 7, 8, 9]; static mut VU: u64 = 0;
struct Garde<T: V>(T); impl<T: V> Drop for Garde<T> { #[inline(never)] fn drop(&mut self) { unsafe { VU = mele(VU, self.0.h()) } } }
#[inline(never)] fn id<T>(x: T) -> T { std::hint::black_box(x) } #[inline(never)] fn boum(c: bool) { if c { panic!() } } #[cold] #[inline(never)] fn gele(x: u64) { std::hint::black_box([x; 20]); }
impl V for () { fn tire(_: &mut R) {} fn h(self) -> u64 { 1 } } impl V for std::convert::Infallible { fn tire(_: &mut R) -> Self { unreachable!() } fn h(self) -> u64 { match self {} } }
impl V for bool { fn tire(r: &mut R) -> bool { r.suivant() & 16 != 0 } fn h(self) -> u64 { self as u64 } } impl V for char { fn tire(r: &mut R) -> char { char::from_u32((r.suivant() >> 9) as u32 % 0x11_0000).unwrap_or('z') } fn h(self) -> u64 { self as u64 } }
impl V for f32 { fn tire(r: &mut R) -> f32 { (r.suivant() >> 40) as f32 / 7.0 - 3000.0 } fn h(self) -> u64 { self.to_bits() as u64 } } impl V for f64 { fn tire(r: &mut R) -> f64 { (r.suivant() >> 20) as f64 / 7.0 - 3e9 } fn h(self) -> u64 { self.to_bits() } }
impl V for std::num::NonZeroU8 { fn tire(r: &mut R) -> Self { Self::new(u8::tire(r)).unwrap_or(Self::MIN) } fn h(self) -> u64 { self.get() as u64 } } impl V for std::num::NonZeroU16 { fn tire(r: &mut R) -> Self { Self::new(u16::tire(r)).unwrap_or(Self::MIN) } fn h(self) -> u64 { self.get() as u64 } }
impl V for std::num::NonZeroI32 { fn tire(r: &mut R) -> Self { Self::new(i32::tire(r)).unwrap_or(Self::MIN) } fn h(self) -> u64 { self.get() as u64 } } impl V for std::num::NonZeroUsize { fn tire(r: &mut R) -> Self { Self::new(usize::tire(r)).unwrap_or(Self::MIN) } fn h(self) -> u64 { self.get() as u64 } }
impl V for std::ptr::NonNull<u32> { fn tire(r: &mut R) -> Self { (&N[r.suivant() as usize >> 9 & 3]).into() } fn h(self) -> u64 { if self == Self::dangling() { 0 } else { unsafe { *self.as_ptr() as u64 } } } } impl V for *const u8 { fn tire(r: &mut R) -> Self { r.suivant() as usize as _ } fn h(self) -> u64 { self as usize as u64 } }
impl V for &'static u32 { fn tire(r: &mut R) -> Self { &N[r.suivant() as usize >> 9 & 3] } fn h(self) -> u64 { *self as u64 } } impl V for &'static [u16] { fn tire(r: &mut R) -> Self { let x = r.suivant() as usize >> 9; &M[x & 3..4 + (x >> 2 & 3)] } fn h(self) -> u64 { self.iter().fold(self.len() as u64, |h, &x| mele(h, x as u64)) } }
impl V for std::cmp::Ordering { fn tire(r: &mut R) -> Self { r.suivant().cmp(&(1 << 63)) } fn h(self) -> u64 { self as i8 as u64 } } impl V for fn(u32) -> u32 { fn tire(r: &mut R) -> Self { if r.suivant() & 64 == 0 { double } else { triple } } fn h(self) -> u64 { self(21) as u64 } }
impl<T: V> V for Option<T> { fn tire(r: &mut R) -> Self { if r.suivant() & 96 == 0 { None } else { Some(T::tire(r)) } } fn h(self) -> u64 { match self { Some(x) => mele(2, x.h()), None => 9 } } }
impl<T: V, E: V> V for Result<T, E> { fn tire(r: &mut R) -> Self { if std::mem::size_of::<E>() > 0 && r.suivant() & 64 == 0 { Err(E::tire(r)) } else { Ok(T::tire(r)) } } fn h(self) -> u64 { match self { Ok(x) => mele(4, x.h()), Err(x) => mele(5, x.h()) } } }
impl<T: V, E: V> V for std::ops::ControlFlow<T, E> { fn tire(r: &mut R) -> Self { if r.suivant() & 64 == 0 { Self::Continue(E::tire(r)) } else { Self::Break(T::tire(r)) } } fn h(self) -> u64 { match self { Self::Break(x) => mele(4, x.h()), Self::Continue(x) => mele(5, x.h()) } } }
impl<A: V> V for (A,) { fn tire(r: &mut R) -> Self { (A::tire(r),) } fn h(self) -> u64 { self.0.h() } } impl<A: V, B: V> V for (A, B) { fn tire(r: &mut R) -> Self { (A::tire(r), B::tire(r)) } fn h(self) -> u64 { mele(self.0.h(), self.1.h()) } }
impl<A: V, B: V, C: V> V for (A, B, C) { fn tire(r: &mut R) -> Self { (A::tire(r), B::tire(r), C::tire(r)) } fn h(self) -> u64 { mele(mele(self.0.h(), self.1.h()), self.2.h()) } }
#[inline(never)] fn passe(n: &str, f: impl Fn(&mut R, &mut u64) -> u64) { let mut r = R(n.len() as u64 * 77 + 5); let (mut h, mut p) = (0u64, 0); for _ in 0..200 { match std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| f(&mut r, &mut h))) { Ok(x) => h = mele(h, x), Err(_) => { p += 1; h ^= 0x55 + p } } h ^= unsafe { VU } } println!("{n} {h:016x} {p}"); }
""" + I + "\n" + "\n".join(s.defs) + "\n" + "\n".join(f for f, _ in fs) + "\nfn main() { std::panic::set_hook(Box::new(|_| {}));\n" + "\n".join(c for _, c in fs) + "\n}\n"
MODES = {"llvm": {"RUSTC_DEV_BACKEND": "llvm"}, "passe": {"RUSTC_LOG": "rustc_codegen_cranelift=info"}, "cranelift": {"CG_CLIF_ENABLE_VERIFIER": "1"}}
def un(g):
    d = f"{S}/{g}"; os.makedirs(d); open(d + "/m.rs", "w").write(programme(g)); s = {}; echappe = []
    for m, env in MODES.items():
        q = subprocess.run([f"{R}/tc/{o.ref or o.tc if m == 'llvm' else o.tc}/bin/rustc", "--edition=2024", "-Awarnings", "-C", f"linker={os.path.expanduser('~/.cargo/cc-rapide')}", "-o", f"{d}/{m}", "m.rs"], cwd=d, env={**os.environ, **env}, capture_output=True, text=True, errors="replace")
        if q.returncode: return g, ("PROGRAMME " if m == "llvm" else "") + f"{m} : rustc {q.returncode}\n" + "\n".join(l for l in q.stderr.splitlines() if " INFO " not in l)[:1500], echappe
        if ("cranelift" in subprocess.run(["readelf", "-p", ".comment", f"{d}/{m}"], capture_output=True, text=True).stdout.lower()) != (m != "llvm"): return g, f"{m} : pas le moteur attendu", echappe
        if m == "passe": echappe = [l.split("goes to Cranelift: ")[1] for l in q.stderr.splitlines() if "goes to Cranelift" in l and re.search(r"\d+g\d+ goes", l)]
        try: q = subprocess.run([f"{d}/{m}"], capture_output=True, text=True, timeout=120, errors="replace")
        except subprocess.TimeoutExpired: return g, f"{m} : ne finit pas", echappe
        s[m] = q.stdout.splitlines() if q.returncode == 0 else q.stdout.splitlines() + [f"code {q.returncode} {q.stderr[-300:]}"]
    e = [f"{x}  |  {m} : {y}" for m in ("passe", "cranelift") for x, y in zip(s["llvm"], s[m] + ["rien"] * len(s["llvm"])) if x != y]
    if not e and not o.garde: shutil.rmtree(d)
    return g, "\n".join(e), echappe
n = 0; E = []; ratés = 0
with cf.ThreadPoolExecutor(o.j) as x:
    for g, e, ech in x.map(un, range(o.g, o.g + o.n)):
        E += ech; ratés += e.startswith("PROGRAMME")
        if e: n += 1; print(f"graine {g} ({S}/{g}) :\n{e[:1500]}", flush=True)
c = {k: E.count(k) for k in sorted(set(E))}; print(f"{o.tc} : {o.n} programmes, {o.n * o.f} fonctions × 200 appels, {n} en échec dont {ratés} que LLVM refuse ; {len(E)} fonctions laissées à Cranelift {c or ''}"); shutil.rmtree(S) if not n and not o.garde else None; sys.exit(bool(n))
