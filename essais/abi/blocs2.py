#!/usr/bin/env python3
"""blocs2.py [-n programmes] [-g graine] [-f fonctions] [-j N] chaîne:réglage… : programmes au hasard faits de flot de contrôle.
Branches, grands match, boucles à étiquettes et sorties multiples, `?`, let-else, unwrap, panic!, assert!, appels #[cold] et chauds, appels indirects (fn, dyn, fermetures qui modifient), catch_unwind, destructeurs avec état,
variables atomiques, tranches, tuples, Option, Result, f32, f64, 128 bits, valeurs relues d'un bloc à l'autre. Référence : l'officiel (LLVM). Même sortie exigée, et le bon moteur."""
from collections import Counter
import argparse, concurrent.futures as cf, os, random, re, shutil, subprocess, sys, tempfile
R = os.path.expanduser("~/.cache/rustc-rapide"); a = argparse.ArgumentParser(); a.add_argument("v", nargs="+"); a.add_argument("-n", type=int, default=6); a.add_argument("-g", type=int, default=1); a.add_argument("-f", type=int, default=30); a.add_argument("-j", type=int, default=6); a.add_argument("--sans128", action="store_true"); a.add_argument("--garde", action="store_true")
o = a.parse_args(); S = tempfile.mkdtemp(prefix="blocs2-")
ENT = "u8 i8 u16 i16 u32 i32 u64 i64 usize u128 i128".split(); POIDS = [4, 3, 3, 2, 6, 4, 5, 4, 3, 1, 1]
if o.sans128: POIDS[-2:] = [0, 0]
COMPO = ["bool", "char", "f32", "f64", "Option<u32>", "Option<i64>", "Result<u32, i8>", "(u32, u8)", "(i64, bool)", "[u32; 4]", "[u8; 9]", "fn(u64) -> u64"]
class F:
    def __init__(s, r, i): s.r, s.i, s.n, s.budget, s.etiq = r, i, 0, r.randint(8, 34), []
    def nom(s, p="v"): s.n += 1; return f"{p}{s.n}"
    def t(s): return s.r.choices(ENT, POIDS)[0]
    def var(s, V, t): c = [v for v in V if v[1] == t]; return s.r.choice(c)[0] if c else None
    def u(s, V, d=1): return s.e(V, "u32", d)
    def e(s, V, t, d=2):
        r = s.r; v = s.var(V, t); c = r.random()
        if d <= 0 or c < .30:
            if v and r.random() < .8: return v
            w = r.choice([v for v in V if v[1] in ENT] or [None])
            return f"({w[0]} as {t})" if w and r.random() < .6 else (f"({r.choice([0, 1, 2, 7, 100])} as {t})" if r.random() < .7 else f"{t}::{r.choice(['MAX', 'MIN'])}")
        x, y = s.e(V, t, d - 1), s.e(V, t, d - 1)
        if c < .50: return f"{x}.wrapping_{r.choice(['add', 'sub', 'mul'])}({y})"
        if c < .56: return f"({x} {r.choice('+-*')} {y})"
        if c < .64: return f"({x} {r.choice('&|^')} {y})"
        if c < .70: return f"{x}.{r.choice(['wrapping_shl', 'wrapping_shr', 'rotate_left', 'rotate_right'])}({s.u(V, d - 1)})"
        if c < .74: return f"{x}.wrapping_{r.choice(['div', 'rem'])}({y} | 1)"
        if c < .78: return f"{x}.{r.choice(['max', 'min', 'saturating_add', 'saturating_sub'])}({y})"
        if c < .82: return f"(if {s.b(V, d - 1)} {{ {x} }} else {{ {y} }})"
        if c < .85: return f"({x}.{r.choice(['leading_zeros', 'trailing_zeros', 'count_ones'])}() as {t})"
        if c < .88:
            f = s.var(V, "fn(u64) -> u64"); return f"({f or r.choice(['DOUBLE', 'FN[(s.get() & 3) as usize]'])}({x} as u64) as {t})"
        if c < .91:
            q = s.var(V, "[u32; 4]"); w = s.var(V, "[u8; 9]")
            return f"({q}[({s.u(V, 0)} & 3) as usize] as {t})" if q else f"({w}[({s.u(V, 0)} % 9) as usize] as {t})" if w else x
        if c < .94: return f"(entier({s.fl(V, r.choice(['f32', 'f64']))} as f64) as {t})"
        if c < .96: q = s.var(V, "Option<u32>"); return f"({q}.unwrap_or({s.u(V, 0)}) as {t})" if q else x
        if c < .97: return f"(s.fetch_{r.choice(['add', 'xor', 'or', 'and', 'sub'])}({x} as u64) as {t})"
        return f"({r.choice(['chaud', 'gele', 'DYN.passe'])}(s, {x} as u64) as {t})" if r.random() < .7 else f"(DYN.passe(s, {x} as u64) as {t})"
    def b(s, V, d=2):
        r = s.r; v = s.var(V, "bool"); c = r.random()
        if v and c < .35: return v if r.random() < .7 else f"!{v}"
        if d <= 0: return v or r.choice(["true", "p3"])
        t = s.t(); cmp = r.choice(["<", "<=", ">", ">=", "==", "!="])
        if c < .66: return f"({s.e(V, t, d - 1)} {cmp} {s.e(V, t, d - 1)})"
        if c < .76: f = r.choice(["f32", "f64"]); return f"({s.fl(V, f)} {cmp} {s.fl(V, f)})"
        if c < .80: return f"{s.fl(V, 'f64')}.is_nan()"
        if c < .86 and s.var(V, "Option<u32>"): q = s.var(V, "Option<u32>"); return r.choice([f"{q}.is_some()", f"{q}.is_none()", f"({q} == Some({s.u(V, 0)}))", f"matches!({q}, Some(x) if x > {s.u(V, 0)})"])
        if c < .89 and s.var(V, "char"): return f"{s.var(V, 'char')}.is_alphanumeric()"
        return f"({s.b(V, d - 1)} {r.choice(['&', '|', '^', '&&', '||'])} {s.b(V, d - 1)})"
    def fl(s, V, t="f64", d=1):
        r = s.r; v = s.var(V, t); c = r.random()
        if d <= 0 or c < .5: return v or r.choice([f"0.0{t}", f"(-0.0{t})", f"{t}::NAN", f"1.5{t}", f"{t}::INFINITY", f"(-7.25{t})"])
        if c < .8: return f"({s.fl(V, t, d - 1)} {r.choice('+-*/')} {s.fl(V, t, d - 1)})"
        if c < .9: return f"({s.e(V, s.t(), 0)} as {t})"
        return f"({s.fl(V, 'f64' if t == 'f32' else 'f32', d - 1)} as {t})" if c < .94 else f"{s.fl(V, t, d - 1)}.{r.choice(['abs()', 'max(1.0)', 'min(2.0)', 'sqrt()'])}"
    def val(s, V, t):
        r = s.r
        if t in ENT: return s.e(V, t)
        if r.random() < .2 and s.var(V, t): return s.var(V, t)
        if t == "bool": return s.b(V)
        if t in ("f32", "f64"): return s.fl(V, t, 2)
        if t == "char": return f"char::from_u32({s.u(V)} % 0xD000).unwrap()"
        if t == "Option<u32>": return r.choice([f"{s.u(V)}.checked_{r.choice(['add', 'sub', 'mul'])}({s.u(V)})", f"if {s.b(V)} {{ Some({s.u(V)}) }} else {{ None }}", f"peut({s.u(V)})", f"(|| {{ let x = peut({s.u(V)})?; if x & 1 == 0 {{ return None; }} peut(x ^ {s.u(V, 0)}) }})()"])
        if t == "Option<i64>": return r.choice([f"{s.e(V, 'i64', 1)}.checked_{r.choice(['add', 'sub', 'mul', 'neg'])}({{}})", f"(if {s.b(V)} {{ Some({s.e(V, 'i64', 1)}) }} else {{ None }})"]).replace("checked_neg({})", "checked_neg()").replace("({})", f"({s.e(V, 'i64', 0)})")
        if t == "Result<u32, i8>": return r.choice([f"essai({s.u(V)})", f"essai({s.u(V)}).and_then(|x| essai(x ^ {s.u(V, 0)}))", f"(|| -> Result<u32, i8> {{ let x = essai({s.u(V)})?; let y = essai(x / 2)?; Ok(x ^ y) }})()"])
        if t == "(u32, u8)": return f"({s.u(V)}, {s.e(V, 'u8')})"
        if t == "(i64, bool)": return f"{s.e(V, 'i64', 1)}.overflowing_{r.choice(['add', 'sub', 'mul'])}({s.e(V, 'i64', 1)})"
        if t == "[u32; 4]": return f"[{s.u(V)}, {s.u(V, 0)}, {s.u(V, 0)}, {s.u(V)}]"
        if t == "[u8; 9]": return f"[{s.e(V, 'u8', 1)}; 9]"
        return r.choice(["DOUBLE", f"FN[({s.u(V, 0)} & 3) as usize]", f"if {s.b(V)} {{ DOUBLE }} else {{ FN[2] }}"])
    def melange(s, n, t):
        if t in ENT or t in ("bool", "char"): x = f"{n} as u64" + (f" ^ ({n} >> 64) as u64" if "128" in t else "")
        elif t == "f32": x = f"nan32({n})"
        elif t == "f64": x = f"nan64({n})"
        elif t[0] == "O": x = f"{n}.map_or(9, |x| x as u64)"
        elif t[0] == "R": x = f"{n}.map_or_else(|e| e as u64, |x| x as u64)"
        elif t == "(u32, u8)": x = f"{n}.0 as u64 ^ ({n}.1 as u64) << 40"
        elif t == "(i64, bool)": x = f"{n}.0 as u64 ^ {n}.1 as u64"
        elif t[0] == "[": x = f"{n}.iter().fold(1u64, |a, x| a.wrapping_mul(31) ^ *x as u64)"
        else: x = f"{n}(3)"
        return f"h = h.rotate_left(7) ^ ({x});"
    def bloc(s, V, prof, boucle):
        r = s.r; V = list(V); L = []
        for _ in range(r.randint(1, 5)):
            if s.budget <= 0: break
            s.budget -= 1; c = r.random(); t = s.t() if r.random() < .55 else r.choice(COMPO); B = lambda W=V, b=boucle: s.bloc(W, prof + 1, b)
            if c < .16:
                n = s.nom("c"); L.append(f"let mut {n}: bool = {s.b(V)};"); V.append((n, "bool"))
                if r.random() < .7: L.append(f"if {n} {{ {B()} }}" + (f" else {{ {B()} }}" if r.random() < .4 else ""))
            elif c < .32: n = s.nom(); L.append(f"let mut {n}: {t} = {s.val(V, t)};"); V.append((n, t))
            elif c < .38:
                n, m, t = s.nom(), s.nom("c"), s.t(); L.append(f"let (mut {n}, mut {m}) = {s.e(V, t, 1)}.overflowing_{r.choice(['add', 'sub', 'mul'])}({s.e(V, t, 1)});"); V += [(n, t), (m, "bool")]
                if r.random() < .6: L.append(f"if {m} {{ {B()} }}")
            elif c < .48:
                W = [v for v in V if v[0][0] not in "pk"]
                if W:
                    n, u = r.choice(W); x = s.val(V, u); k = r.random()
                    if u[0] == "[" and k < .6: z = 4 if u == "[u32; 4]" else 9; L.append(f"{{ let i = ({s.u(V)} {'%' if r.random() < .9 else '&'} {z}) as usize; let w = {s.e(V, u[1:].split(';')[0], 1)}; {n}[i] {r.choice(['=', '^='])} w; }}")
                    elif u[0] == "(" and k < .5: L.append(f"{n}.{0} = {s.e(V, u[1:].split(',')[0], 1)};")
                    else: L.append(f"{n} = {x};" if k < .8 else f"{{ let w = {x}; ecrit(&mut {n}, w); }}" if k < .9 else f"{{ let mut f = |x| {n} = x; let w = {x if n not in x else s.defaut(u)}; f(w); }}")
            elif c < .505 and len(W2 := [v for v in V if v[0][0] not in "pk"]) > 1:  # échanger deux variables, ou en faire tourner trois
                n, u = r.choice(W2); M = [v[0] for v in W2 if v[1] == u]; r.shuffle(M)
                if len(M) > 1: L.append(f"{{ let w = {M[0]}; " + " ".join(f"{x} = {y};" for x, y in zip(M[:3], M[1:3])) + f" {M[:3][-1]} = w; }}")
            elif c < .54: L.append(f"{r.choice(['gele', 'gele', 'chaud'])}(s, {s.e(V, 'u64', 1)});")
            elif c < .57: L.append(f"let g{s.n}_ = Chute(s, {s.u(V)}, {s.b(V)});")
            elif c < .66 and prof < 3:
                l = s.nom("'l"); k = s.nom("k"); s.etiq.append(l); W = V + [(k, "u32")]; f = r.random()
                if f < .5: L.append(f"{l}: for {k} in 0..{r.randint(1, 5)}u32 {{ {B(W, True)} }}")
                elif f < .8: L.append(f"let mut {k} = 0u32; {l}: while {k} < {r.randint(1, 6)} && {s.b(V, 1)} {{ {k} += 1; {B(W, True)} }}")
                else: n = s.nom(); q = s.t(); L.append(f"let mut {k} = 0u32; let mut {n}: {q} = {l}: loop {{ {k} += 1; if {k} > {r.randint(1, 5)} {{ break {s.e(V, q)}; }} {B(W, False)} if {s.b(V)} {{ break {l} {s.e(V, q)}; }} }};"); V.append((n, q))
                s.etiq.pop()
            elif c < .72 and prof < 3:
                q = s.var(V, "Option<u32>"); w = s.var(V, "Result<u32, i8>"); x = s.nom("k")
                if q and r.random() < .6: L.append(f"if let Some({x}) = {q} {{ {B(V + [(x, 'u32')])} h ^= {x} as u64; }}" + (f" else {{ {B()} }}" if r.random() < .5 else ""))
                elif w: L.append(f"match {w} {{ Ok({x}) if {x} > {s.u(V, 0)} => {{ {B(V + [(x, 'u32')])} }} Ok(_) => {{ {B()} }} Err({x}) => {{ {B(V + [(x, 'i8')])} }} }}")
            elif c < .80 and prof < 3:  # beaucoup de branches : une table de sauts
                q = s.t(); k = r.choice([3, 5, 9, 14]); vs = r.sample(range(0, 30), k) if r.random() < .5 else list(range(k)); u = s.nom(); rt = s.t(); pleines = set(r.sample(vs, min(3, k)))
                L.append(f"let mut {u}: {rt} = match {s.e(V, q, 1)} {{ " + " ".join(f"{v} => {{ {B() if v in pleines else ''} {s.e(V, rt, 1)} }}" for v in vs) + f" _ => {{ {s.e(V, rt, 1)} }} }};"); V.append((u, rt))
            elif c < .84: L.append(r.choice([f"if {s.b(V)} {{ panic!(\"p{{}}\", {s.u(V, 0)}); }}", f"assert!({s.b(V)} || {s.b(V)} || s.get() & 7 != 0);", f"h ^= peut({s.u(V)}).unwrap_or_else(|| chaud(s, 3) as u32) as u64;", f"if s.get() & 15 == 0 {{ h ^= peut({s.u(V)}).unwrap() as u64; }}", f"if s.get() & 15 == 1 {{ h ^= essai({s.u(V)}).expect(\"rate\") as u64; }}"]))
            elif c < .89 and prof < 2:
                n = s.nom("c"); L.append(f"let mut {n}: bool = catch_unwind(AssertUnwindSafe(|| {{ {s.bloc(V, 3, False).replace('return h;', 'return;')} }})).is_err();"); V.append((n, "bool"))
            elif c < .93 and (boucle or s.etiq): L.append(f"if {s.b(V)} {{ {r.choice(['break', 'continue'])}{' ' + r.choice(s.etiq) if s.etiq and not boucle and False else ''}; }}" if boucle else "")
            elif c < .96: n = s.nom("k"); L.append(f"let Some({n}) = peut({s.u(V)}) else {{ {s.melange('p0', 'u32')} return h; }};"); V.append((n, "u32"))
            elif prof > 0: L.append(f"if {s.b(V)} {{ return h; }}")
        for n, u in r.sample(V, min(len(V), r.randint(1, 4))) if prof else V: L.append(s.melange(n, u))
        return " ".join(L)
    def defaut(s, t): return {"bool": "true", "char": "'q'", "f32": "2.5", "f64": "-0.5", "Option<u32>": "None", "Option<i64>": "Some(-4)", "Result<u32, i8>": "Err(-7)", "(u32, u8)": "(9, 200)", "(i64, bool)": "(-1, false)", "[u32; 4]": "[6; 4]", "[u8; 9]": "[7; 9]", "fn(u64) -> u64": "DOUBLE"}.get(t, "11")
    def texte(s): return f"#[inline(never)] fn g{s.i}(p0: u32, p1: i64, p2: u8, p3: bool, p4: f64, p5: u16, p6: &[u32; 4], p7: i32, p8: u64, s: &Etat) -> u64 {{ let mut h = 0u64;\n{s.bloc([('p0', 'u32'), ('p1', 'i64'), ('p2', 'u8'), ('p3', 'bool'), ('p4', 'f64'), ('p5', 'u16'), ('p7', 'i32'), ('p8', 'u64')], 0, False)}\nh ^ p6[1] as u64 }}"
TETE = """#![allow(warnings)]
use std::hint::black_box as bb; use std::panic::*; use std::sync::atomic::{AtomicU64, AtomicU8, AtomicBool, Ordering::*};
pub struct Etat(AtomicU64, AtomicU8); impl Etat { fn get(&self) -> u64 { self.0.load(Relaxed) } fn set(&self, x: u64) { self.0.store(x, Release) }
 fn fetch_add(&self, x: u64) -> u64 { self.0.fetch_add(x, SeqCst) } fn fetch_sub(&self, x: u64) -> u64 { self.0.fetch_sub(x, SeqCst) } fn fetch_xor(&self, x: u64) -> u64 { self.1.fetch_xor(x as u8, AcqRel) as u64 ^ self.0.fetch_xor(x >> 9, AcqRel) } fn fetch_or(&self, x: u64) -> u64 { self.1.fetch_or(x as u8 & 0x15, AcqRel) as u64 }
 fn fetch_and(&self, x: u64) -> u64 { self.1.fetch_and(x as u8 | 0x81, AcqRel); loop { let v = self.0.load(Acquire); if self.0.compare_exchange_weak(v, v.rotate_left(1), AcqRel, Relaxed).is_ok() { return v } } } }
#[cold] #[inline(never)] fn gele(s: &Etat, x: u64) -> u64 { s.set(s.get().wrapping_mul(0x5851F42D4C957F2D).wrapping_add(x | 1)); salit(!x); s.get() >> 7 }
#[inline(never)] fn chaud(s: &Etat, x: u64) -> u64 { s.set(s.get() ^ x.rotate_left(9)); salit(x); s.get().wrapping_add(x) }
#[inline(never)] fn salit(x: u64) { let t = [x; 40]; bb(&t); }
#[inline(never)] fn ecrit<T>(p: &mut T, x: T) { *p = x; }
#[inline(never)] fn peut(x: u32) -> Option<u32> { if x % 5 == 2 { None } else { Some(x ^ 0x55) } }
#[inline(never)] fn essai(x: u32) -> Result<u32, i8> { if x % 7 == 3 { Err(-(x as i8 & 0x7f)) } else { Ok(x.wrapping_mul(3)) } }
#[inline(never)] fn entier(x: f64) -> i64 { x as i64 }
struct Chute<'a>(&'a Etat, u32, bool); impl Drop for Chute<'_> { fn drop(&mut self) { let c = self.1 > 77; if c ^ self.2 { gele(self.0, self.1 as u64); } if std::thread::panicking() { chaud(self.0, c as u64); } self.0.set(self.0.get().rotate_left(3) ^ c as u64) } }
trait Passe { fn passe(&self, s: &Etat, x: u64) -> u64; } struct Pa(u64); struct Pb; impl Passe for Pa { fn passe(&self, s: &Etat, x: u64) -> u64 { if x & 7 == 3 { gele(s, x) } else { x ^ self.0 } } } impl Passe for Pb { fn passe(&self, s: &Etat, x: u64) -> u64 { x.swap_bytes() } }
static DYN: &(dyn Passe + Sync) = &Pa(0x1234567); fn double(x: u64) -> u64 { x.wrapping_mul(2) } fn plus(x: u64) -> u64 { x.wrapping_add(13) } const DOUBLE: fn(u64) -> u64 = double; static FN: [fn(u64) -> u64; 4] = [double, plus, u64::swap_bytes, u64::reverse_bits];
fn nan32(x: f32) -> u64 { if x.is_nan() { 7 } else { x.to_bits() as u64 } } fn nan64(x: f64) -> u64 { if x.is_nan() { 7 } else { x.to_bits() } }
"""
def programme(g):
    r = random.Random(g); return TETE + "\n".join(F(r, i).texte() for i in range(o.f)) + "\nfn main() { set_hook(Box::new(|_| {})); let s = Etat(AtomicU64::new(5), AtomicU8::new(0));\n" + "\n".join(f"let mut q = (0u64, 0u32, 0u64); for i in 0..50u32 {{ let y = s.get(); match catch_unwind(AssertUnwindSafe(|| g{i}(if i % 3 == 0 {{ i }} else {{ y as u32 }}, [0, -1, i64::MAX, y as i64][i as usize % 4], (y >> 20) as u8 >> (i % 8), i & 1 == 1, [0.5, f64::NAN, -3e9, y as f64][(y % 4) as usize], y as u16, &[i, y as u32, 3, 4], i as i32 - 20, !y >> (i % 64), &s))) {{ Ok(v) => q.0 = q.0.rotate_left(5) ^ v, Err(e) => {{ q.1 += 1; q.2 ^= e.downcast_ref::<String>().map_or(1, |x| x.len() as u64) }} }} chaud(&s, i as u64); }} println!(\"g{i} {{q:?}} {{:x}}\", s.get());" for i in range(o.f)) + "\n}\n"
def construit(d, v):
    t, _, x = v.partition(":"); b = f"{d}/" + re.sub(r"[^a-z0-9.]", "", v)
    q = subprocess.run([f"{R}/tc/{t}/bin/rustc", "--edition=2024", "-Cdebug-assertions=on", "-Aarithmetic_overflow", "-Aunconditional_panic", "-Clinker-features=-lld", "--crate-name", "m", "-o", b, "m.rs"], cwd=d, env={**os.environ, "RELECTURE": x, "RUSTC_WRAPPER": "", "RUSTC_LOG": "rustc_codegen_cranelift=info"}, capture_output=True, text=True, errors="replace")
    if q.returncode: return v, f"rustc {q.returncode}\n" + "\n".join(l for l in q.stderr.splitlines() if " INFO " not in l)[-60000:], []
    if ("cranelift" in subprocess.run(["readelf", "-p", ".comment", b], capture_output=True, text=True).stdout.lower()) != (t != "1.100.1"): return v, "pas le moteur attendu", []
    ech = re.findall(r"\d+g\d+ goes to Cranelift: (.*)", q.stderr)
    try: q = subprocess.run([b], capture_output=True, text=True, timeout=40, errors="replace")
    except subprocess.TimeoutExpired: return v, "ne finit pas", ech
    os.remove(b); return v, q.stdout + (f"code {q.returncode} {q.stderr[-200:]}" if q.returncode else ""), ech
V = ["1.100.1"] + o.v; mal = {v: [0, 0, "", []] for v in V}; refus = 0
with cf.ThreadPoolExecutor(o.j) as x:
    P = []
    for g in range(o.g * 1000, o.g * 1000 + o.n): d = f"{S}/{g}"; os.makedirs(d); open(d + "/m.rs", "w").write(programme(g)); P.append((g, d, [x.submit(construit, d, v) for v in V]))
    for g, d, L in P:
        s = {}; garde = o.garde
        for f in L: v, t, n = f.result(); s[v] = t; mal[v][3] += n
        ref = s["1.100.1"]
        if ref.startswith("rustc") or ref == "ne finit pas": refus += 1; refus < 4 and print(f"graine {g} : l'officiel refuse : {[l for l in ref.splitlines() if l.startswith('error') or '-->' in l][:6] or ref}"); garde or shutil.rmtree(d); continue
        for v in o.v:
            e = [(x, y) for x, y in zip(ref.splitlines(), s[v].splitlines() + [""] * o.f) if x != y]
            if e: mal[v][0] += 1; mal[v][1] += len(e); mal[v][2] = mal[v][2] or f"{d}/m.rs : {e[0][0][:90]} | {e[0][1][:160]}"; garde = True
        if not garde: shutil.rmtree(d)
print(f"{o.n} programmes, {(o.n - refus) * o.f} fonctions × 50 appels, {refus} refusés par l'officiel")
for v in o.v: print(f"  {v} : {mal[v][0]} programmes avec un écart ; {len(mal[v][3])} fonctions à Cranelift {dict(Counter(mal[v][3]).most_common(6))} {mal[v][2]}")
if not any(mal[v][0] for v in o.v) and not o.garde: shutil.rmtree(S)
