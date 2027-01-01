#!/usr/bin/env python3
"""calculs.py <chaîne> [-n programmes] [-j N] [-g graine] : des programmes Rust tirés au hasard, compilés par LLVM et par Cranelift ; même sortie, même code, mêmes messages de panique.
Calculs sur tous les types (débordements, décalages, conversions, i128, flottants), atomiques, structures, énumérations, tranches, fermetures, destructeurs pendant une panique rattrapée."""
import argparse, concurrent.futures as cf, os, random, re, subprocess, tempfile, shutil, sys
R = os.path.expanduser("~/.cache/rustc-rapide"); a = argparse.ArgumentParser(); a.add_argument("tc"); a.add_argument("-n", type=int, default=100); a.add_argument("-j", type=int, default=12); a.add_argument("-g", type=int, default=1); a.add_argument("-O", action="store_true"); a.add_argument("--garde", action="store_true"); a.add_argument("--traces", action="store_true", help="compare aussi les traces des paniques, fonction, ligne et colonne"); a.add_argument("--direct", action="store_true", help="seulement ce que le générateur en une passe sait faire (une opération de trop renvoie toute la fonction à Cranelift), et des constantes nues ; compte les fonctions g* qui lui échappent"); o = a.parse_args()
S = tempfile.mkdtemp(prefix="calculs-"); ENT = [t for t in "u8 i8 u16 i16 u32 i32 u64 i64 u128 i128 usize isize".split() if not o.direct or "128" not in t]; FL = ["f32", "f64"]; bits = lambda t: 64 if "size" in t else int(t[1:])
class G:
    def __init__(s, g): s.r = random.Random(g); s.n = 0; s.v = {}; s.prof = 0
    def lit(s, t):
        r = s.r
        if t == "bool": return r.choice(["true", "false"])
        if t == "char": return r.choice(["'a'", "'é'", "'\\u{10ffff}'", "'\\0'"])
        if t in FL: return r.choice([f"{r.randint(-999, 999)}.5{t}", f"{t}::MAX", f"{t}::INFINITY", f"{t}::NAN.abs()", f"-0.0{t}", f"0.1{t}", f"{t}::MIN_POSITIVE", f"{r.randint(1, 9)}e{r.randint(-30, 30)}{t}"]) if r.random() < .5 else f"({r.randint(-999, 999)}.25{t})"
        b = bits(t); v = r.choice([0, 1, 2, 3, 7, 8, (1 << (b - 1)) - 1, r.getrandbits(b), r.getrandbits(b // 2), r.getrandbits(4)]); v &= (1 << b) - 1
        if t[0] == "i" and v >> (b - 1): v -= 1 << b
        return f"({v}{t})" if v != -(1 << (b - 1)) else f"{t}::MIN"
    def var(s, t): x = [n for n, u in s.v.items() if u == t]; return s.r.choice(x) if x else None
    def e(s, t, p=0):
        r = s.r
        if p > 4 or r.random() < .15: v = s.var(t); return v if v and r.random() < .8 else s.lit(t) if o.direct and r.random() < .6 else f"bb({s.lit(t)})"
        q = lambda u=t: s.e(u, p + 1); k = r.random()
        if k < .08: return f"(if {q('bool')} {{ {q()} }} else {{ {q()} }})"
        if k < .12: return f"{{ let x = {q()}; x }}"
        if t == "bool":
            u = r.choice(ENT + FL + ["char", "bool"]); c = r.random()
            if c < .6: return f"({q(u)} {r.choice(['==', '!=', '<', '>', '<=', '>='])} {q(u)})"
            if c < .8: return f"({q()} {r.choice(['&&', '||', '^', '&', '|'])} {q()})"
            if c < .9: return f"(!{q()})"
            u = r.choice(ENT); return f"{q(u)}.{r.choice(['checked_add', 'checked_mul', 'checked_sub', 'checked_div', 'checked_rem'])}({q(u)}).is_some()"
        if t == "char": return f"char::from_u32({q('u32')} % 0xd800).unwrap()"
        if t in FL:
            c = r.random(); u = r.choice(ENT + FL)
            if c < .35: return f"n({q()} {r.choice('+-*/%')} {q()})" if t == "f64" else f"n32({q()} {r.choice('+-*/%')} {q()})"
            if c < .6: return f"({q(u if not o.direct or u not in ('u64', 'usize') else 'i64')} as {t})"
            if c < .8: return f"{q()}.{r.choice(['abs', 'floor', 'ceil', 'trunc', 'round', 'sqrt', 'round_ties_even', 'fract', 'to_degrees'])}()" if r.random() < .8 else f"{q()}.mul_add({q()}, {q()})"
            if c < .9: return f"{q()}.{r.choice(['min', 'max', 'copysign'])}({q()})"
            return f"{t}::from_bits({q('u32' if t == 'f32' else 'u64')}).{'max(0.0)'}"
        c = r.random(); u = r.choice(ENT)
        if o.traces and r.random() < .12: return f"{q()}.min({q()}).boum({q()}).max({q()})"
        if c < .22: return f"{q()}.{r.choice(['wrapping_add', 'wrapping_sub', 'wrapping_mul', 'saturating_add', 'saturating_sub', 'saturating_mul', 'abs_diff' if t[0] == 'u' else 'wrapping_add', 'min', 'max', 'midpoint' if t[0] == 'u' else 'max'])}({q()})"
        if c < .32: return f"({q()} {r.choice('+-*/%')} {q()})"
        if c < .40: return f"({q()} {r.choice('&|^')} {q()})"
        if c < .47: return f"{q()}.{r.choice(['wrapping_shl', 'wrapping_shr', 'rotate_left', 'rotate_right'])}({q('u32')})"
        if c < .51: return f"({q()} {r.choice(['<<', '>>'])} ({q(u)} & {r.choice([3, 7, 31, 127])}))" 
        if c < .66: return f"({q(r.choice(ENT + (FL if not o.direct else []) + ['bool'] + (['char'] if t != 'x' else [])) if r.random() < .8 else u)} as {t})" if r.random() < .99 else f"(!{q()})"
        if c < .74: f = r.choice(["count_ones", "leading_zeros", "trailing_zeros", "leading_ones", "trailing_ones", "count_zeros"]); return f"({q(u)}.{f}() as {t})"
        if c < .79: return f"{q()}.{r.choice(['swap_bytes', 'reverse_bits', 'to_be', 'to_le'])}()"
        if c < .84: f = r.choice(["overflowing_add", "overflowing_sub", "overflowing_mul"]); return f"{{ let (x, o) = {q()}.{f}({q()}); if o {{ x ^ 1 }} else {{ x }} }}"
        if c < .88: f = r.choice(["checked_div", "checked_rem", "checked_add", "checked_pow" if False else "checked_mul", "checked_div_euclid", "checked_rem_euclid"]); return f"{q()}.{f}({q()}).unwrap_or({q()})"
        if c < .91: return f"[{q()}, {q()}, {q()}][({q('usize')}) % {r.choice([3, 3, 3, 4])}]"
        if c < .925:  # des valeurs voisines, près des bords de chaque taille
            b = bits(u); bord = [0, 1 << (b - 1), 1 << b] + [1 << k for k in (31, 32, 63, 64, 127) if k < b]; vs = set()
            for _ in range(r.randint(1, 4)): m = r.choice(bord) + r.randint(-3, 2); vs |= {(m + i) % (1 << b) for i in range(r.choice([1, 1, 2, 3, 6]))}
            f = lambda v: f"{v - (1 << b) if u[0] == 'i' and v >> (b - 1) else v}{u}"; vs = sorted(vs); x = r.choice(vs); k = [f"{f(v)} => {s.lit(t)}" for v in vs]; r.shuffle(k)
            return f"(match {r.choice([q(u), 'bb(' + ('(' + f((x + r.choice([0, 0, 0, 1, -1])) % (1 << b)) + ')') + ')'])} {{ {', '.join(k)}, _ => {q()} }})"
        if c < .94: return f"(match {q(u)} {{ 0 => {q()}, 1..=9 => {q()}, x if x % 2 == 0 => {q()}, _ => {q()} }})"
        if c < .97 and t not in ("u128", "i128"): return f"atomique_{t}({q()}, {q()}, {r.choice([0, 1, 2, 3, 4, 7, 8]) if o.direct else r.randrange(9)})"
        return f"(!{q()})"
    def bloc(s, d):
        r = s.r; garde = dict(s.v); L = []
        for _ in range(r.randint(2, 6)):
            if r.random() < .15: L.append("gele();")
            if r.random() < .15:  # une condition nommée, testée tout de suite et relue plus loin, souvent à travers un appel froid
                s.n += 1; n = s.n; L.append(f"let mut v{n}: bool = {s.e('bool', 1)};"); s.v[f"v{n}"] = "bool"; L.append(f"if v{n} {{ {r.choice(['gele();', ''])} {s.sous(d) if d < 2 else ''} }}")
            k = r.random(); t = r.choice(ENT + ENT + FL + ["bool", "char"]); s.n += 1; n = s.n
            if o.direct and r.random() < .25: L.append(s.serre(n)); continue
            if k < .4: L.append(f"let mut v{n}: {t} = {s.e(t)};"); s.v[f"v{n}"] = t
            elif k < .5 and s.v: w, u = r.choice(list(s.v.items())); L.append(f"{w} = {s.e(u, 1)};")
            elif k < .6: L.append(f"let _d{n} = D(\"d{n}\", {s.e('u8', 3)} as u64);")
            elif k < .7 and d < 3: L.append(f"for i{n} in 0..{r.randint(1, 4)}u32 {{ " + s.sous(d, {f"i{n}": None}) + (f" if i{n} == {r.randint(0, 3)} {{ {r.choice(['break', 'continue'])}; }} " if r.random() < .5 else "") + " }")
            elif k < .8 and d < 3: L.append(f"if {s.e('bool', 2)} {{ {s.sous(d)} }} else {{ {s.sous(d)} }}")
            elif k < .86: u = r.choice(ENT + FL); L.append(f"let f{n} = |x: {t}, y: {u}| -> {t} {{ if {s.e('bool', 3)} {{ return x; }} let z = y; {s.e(t, 3)} }}; let v{n} = f{n}({s.e(t, 3)}, {s.e(u, 3)}); println!(\"{n} {{:?}}\", {'v' + str(n)});")
            elif k < .92: u = r.choice(ENT); L.append(f"let e{n} = if {s.e('bool', 3)} {{ E::A({s.e(t if t in ENT else 'u8', 3)} as u8, {s.e('u64', 3)}) }} else if {s.e('bool', 3)} {{ E::B(Box::new({s.e('i64' if o.direct else 'i128', 3)})) }} else {{ E::C {{ x: {s.e('f32', 3)}, d: D(\"e{n}\", {n}) }} }}; e{n}.montre();")
            elif k < .96: L.append(f"let mut t{n} = vec![{', '.join(s.e(t, 3) for _ in range(r.randint(1, 5)))}]; t{n}.reverse(); println!(\"{n} {{:?}} {{:?}}\", t{n}, t{n}.iter().rev().take({r.randint(0, 3)}).collect::<Vec<_>>());")
            else: L.append(f"println!(\"r{n} {{:?}}\", std::panic::catch_unwind(|| {{ let _d = D(\"p{n}\", 1); {s.e(t, 1)} }}).map_err(|_| ()));")
        for w, u in s.v.items():
            if w not in garde: L.append(f'println!("{w} {{:?}}", {w});')
        s.v = garde; return "\n".join(L)
    def serre(s, n):
        """Beaucoup de valeurs vivantes, échangées à chaque tour ; ou un appel avec plus d'arguments que de registres."""
        r = s.r
        if r.random() < .6:
            ts = [r.choice(ENT + FL) for _ in range(r.randint(2, 3))]; vs = [(f"w{n}_{i}", r.choice(ts)) for i in range(r.randint(3, 14))]; par = {t: [v for v, u in vs if u == t] for t in ts}
            tour = []
            for t, l in par.items():
                if len(l) > 1: m = l[:]; r.shuffle(m); f = lambda x: x if r.random() < .6 or t in FL else f"{x}.{r.choice(['wrapping_add', 'wrapping_mul', 'wrapping_sub', 'rotate_left' if t == 'u32' else 'min'])}({r.choice(l)})" if r.random() < .5 else f"({x} {r.choice('&|^')} {r.choice(l + [s.lit(t)])})"; tour.append(f"({', '.join(l)}) = ({', '.join(f(x) for x in m)});")
                elif l and t not in FL: tour.append(f"{l[0]} = ({l[0]} {r.choice(['^', '|', '&'])} {s.lit(t)}) {r.choice(['<<', '>>'])} (c{n} & 7);")
            r.shuffle(tour); a, b = r.choice(vs), r.choice([v for v in vs]); sortie = f"if {a[0]} {r.choice(['<', '==', '>='])} {s.lit(a[1])} {{ {r.choice(['break', 'continue'])}; }}"
            return " ".join(f"let mut {v}: {t} = {s.e(t, 3)};" for v, t in vs) + f" let mut c{n} = 0u32; while c{n} < {r.randint(1, 9)} {{ c{n} += 1; " + " ".join(tour[:1] + ([sortie] if r.random() < .6 else []) + tour[1:]) + " } " + f'println!("w{n} {{c{n}}} ' + " ".join(f"{{{v}:?}}" for v, _ in vs) + '");'
        ts = [r.choice(ENT + FL + ["bool", "char", "P", "T3", "&'static str"]) for _ in range(r.randint(5, 17))]; val = lambda t: f"P({s.e('u8', 4)}, {s.e('f64', 4)})" if t == "P" else f"T3({s.e('u64', 4)}, {s.e('i16', 4)}, {s.e('u32', 4)}, {s.e('f32', 4)})" if t == "T3" else f'"{r.choice(["", "a", "été"])}"' if t == "&'static str" else s.e(t, 4)
        ret = r.randrange(len(ts)); g = r.random() < .5
        return f"{{ #[inline(never)] fn h{n}({', '.join(f'x{i}: {t}' for i, t in enumerate(ts))}) -> ({ts[ret]}, u32) {{ println!(\"h{n} " + " ".join(f"{{x{i}:?}}" for i in range(len(ts))) + f"\"); (x{ret}, {n}) }} let f: fn({', '.join(ts)}) -> ({ts[ret]}, u32) = {f'bb(h{n})' if g else f'h{n}'}; println!(\"{{:?}}\", f({', '.join(map(val, ts))})); }}"
    def sous(s, d, plus={}): return s.bloc(d + 1)
def programme(g):
    s = G(g); F = []
    for k in range(12): s.v = {}; F.append(f"#[inline(never)] fn g{k}() {{ let _g = D(\"g{k}\", 0); {s.bloc(0)} }}")
    at = "\n".join(f"""#[inline(never)] fn atomique_{t}(a: {t}, b: {t}, k: u8) -> {t} {{ use std::sync::atomic::*; let x = Atomic{'U' if t[0] == 'u' else 'I'}{t[1:]}::new(a); let o = Ordering::SeqCst; let r = match k {{ 0 => x.fetch_add(b, o), 1 => x.fetch_sub(b, o), 2 => x.fetch_and(b, o), 3 => x.fetch_or(b, o), 4 => x.fetch_xor(b, o), {'' if o.direct else '5 => x.fetch_max(b, o), 6 => x.fetch_min(b, o),'} 7 => x.swap(b, o), 8 => x.fetch_nand(b, o), _ => x.compare_exchange(a, b, o, o).unwrap() }}; r ^ x.load(o) }}""" for t in ENT if "128" not in t)
    return f"""#![allow(warnings)]
use std::hint::black_box as bb;
struct D(&'static str, u64); impl Drop for D {{ fn drop(&mut self) {{ println!("fin {{}} {{}} {{}}", self.0, self.1, std::thread::panicking()); }} }}
fn n(x: f64) -> f64 {{ if x.is_nan() {{ f64::NAN.abs() }} else {{ x }} }} fn n32(x: f32) -> f32 {{ if x.is_nan() {{ f32::NAN.abs() }} else {{ x }} }}
#[cold] #[inline(never)] fn gele() {{ bb([1u64; 20]); }}
#[derive(Debug, Clone, Copy)] struct P(u8, f64); #[derive(Debug, Clone, Copy)] struct T3(u64, i16, u32, f32);
enum E {{ A(u8, u64), B(Box<{'i64' if o.direct else 'i128'}>), C {{ x: f32, d: D }} }} impl E {{ #[inline(never)] fn montre(&self) {{ match self {{ E::A(a, b) if *a > 9 => println!("A+ {{a}} {{b}}"), E::A(a, b) => println!("A {{a}} {{b}}"), E::B(x) => println!("B {{x}}"), E::C {{ x, d }} => println!("C {{x:?}} {{}}", d.0) }} }} }}
trait Boum {{ fn boum(self, o: Self) -> Self; }} {' '.join(f'impl Boum for {t} {{ #[inline(never)] fn boum(self, o: {t}) -> {t} {{ if o as u8 % 9 == 3 {{ None::<{t}>.expect("boum") }} else {{ self }} }} }}' for t in ENT)}
{at}
{chr(10).join(F)}
fn main() {{ {' '.join(f'println!("== g{k} {{}}", std::panic::catch_unwind(g{k}).is_ok());' for k in range(12))} }}
"""
def un(g):
    d = f"{S}/{g}"; os.makedirs(d); t = programme(g); r = []; h = random.Random(g); t = re.sub(r"\)\.(?=[a-z])", lambda m: ")\n    ." if h.random() < .4 else ").", t) if o.traces else t; open(d + "/m.rs", "w").write(t)
    for b in ("llvm", ""):
        e = {**os.environ, **({"RUSTC_DEV_BACKEND": b} if b else {})}; q = subprocess.run([f"{R}/tc/{o.tc}/bin/rustc", "--edition=2024", "-Awarnings", "-A", "arithmetic_overflow", "-A", "unconditional_panic", "-g", *(["-O"] if o.O and b else []), *(["-Cdebug-assertions=on"] if o.O else []), "-o", f"m{b}", "m.rs"], cwd=d, env={**e, **({"RUSTC_LOG": "rustc_codegen_cranelift=info"} if o.direct and not b else {})}, capture_output=True, text=True, errors="replace")
        if o.direct and not b: ECHAPPE.extend(x for x in q.stderr.splitlines() if "goes to Cranelift" in x and re.search(r" _RNv\w*?1m(g\d+|2g\d|3g\d\d) goes", x)); q.stderr = "\n".join(x for x in q.stderr.splitlines() if " INFO " not in x)
        if q.returncode: i = q.stderr.find("error"); return g, f"construction {b} : " + q.stderr[max(i, 0):max(i, 0) + 500]
        if not b: CLIF.append("cranelift" in subprocess.run(["readelf", "-p", ".comment", f"{d}/m"], capture_output=True, text=True).stdout.lower())
        try: q = subprocess.run([f"{d}/m{b}"], capture_output=True, text=True, timeout=60, errors="replace", env={**os.environ, **({"RUST_BACKTRACE": "1"} if o.traces else {})})
        except subprocess.TimeoutExpired: return g, f"bloqué {b}"
        # avec Cranelift, la trace n'a pas les fonctions de std fondues dans une autre : seules celles du programme sont comparées
        err = "\n".join(l for l in q.stderr.splitlines() if not l.startswith("thread") and "RUST_BACKTRACE" not in l and "__rust_try" not in l); err = "\n".join(l for l in err.splitlines() if not re.match(r" +(\d+: |at )", l) or re.match(r" +\d+: <?m::", l) or "/m.rs:" in l); err = re.sub(r"(?m)^ +\d+: ", "", err); r.append((q.returncode, q.stdout, err))
    if r[0] == r[1]: o.garde or shutil.rmtree(d); return g, "", r[0][2].count("\n"), r[0][1].count("\n")
    if r[0][0] != r[1][0]: return g, f"codes {r[0][0]} et {r[1][0]} : {r[1][2][-300:]}"
    x = next(((p, q) for i in (1, 2) for p, q in zip(r[0][i].splitlines(), r[1][i].splitlines()) if p != q), ("?", "?")); return g, f"LLVM « {x[0][:120]} » Cranelift « {x[1][:120]} »"
n = l = p = 0; CLIF = []; ECHAPPE = []
with cf.ThreadPoolExecutor(o.j) as x:
    for g, r, *k in x.map(un, range(o.g, o.g + o.n)):
        if k: p += k[0]; l += k[1]
        if r: n += 1; print(f"  graine {g} : {r}") if n <= 12 else None
print(f"{o.tc} : {o.n} programmes, {l} lignes comparées, {p} lignes de panique, {sum(CLIF)} par Cranelift, {n} en échec" + (f" ; {len(ECHAPPE)} fonctions g* sur {12 * o.n} laissées à Cranelift : " + str(sorted({(x.split("Cranelift: ")[1], sum(y.endswith(x.split("Cranelift: ")[1]) for y in ECHAPPE)) for x in ECHAPPE}, key=lambda x: -x[1])[:6]) if o.direct else ""), "" if not n and not o.garde else S); shutil.rmtree(S) if not n and not o.garde else None; sys.exit(bool(n))
