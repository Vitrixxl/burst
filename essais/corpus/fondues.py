#!/usr/bin/env python3
"""fondues.py [-n N] [-g graine] [-f fonctions] [-j N] chaîne:réglage… : deux crates au hasard. « dep » n'a que des #[inline(always)] (scalaires, couples, emprunts modifiables, tableaux locaux, appels entre elles) ; la crate principale les appelle
dans des boucles et des blocs froids, avec des arguments et une destination qui se recouvrent (x = f(x), s.a = f(s.b, &mut s.c), t[i] = f(t[j])). Référence : l'officiel. Compte les appels vraiment fondus. Le réglage va dans CD_TORTURE et RELECTURE."""
import argparse, concurrent.futures as cf, os, random, re, shutil, subprocess, tempfile
R = os.path.expanduser("~/.cache/rustc-rapide"); a = argparse.ArgumentParser(); a.add_argument("v", nargs="+"); a.add_argument("-n", type=int, default=4); a.add_argument("-g", type=int, default=1); a.add_argument("-f", type=int, default=25); a.add_argument("-j", type=int, default=4); a.add_argument("--garde", action="store_true"); o = a.parse_args(); S = tempfile.mkdtemp(prefix="fondues-")
ENT = "u8 i8 u16 i16 u32 i32 u64 i64 usize u128".split(); P = {"(u32, u8)": ("u32", "u8"), "(u64, bool)": ("u64", "bool"), "(i8, u64)": ("i8", "u64"), "(f64, u16)": ("f64", "u16"), "(u32, u32)": ("u32", "u32"), "(u64, usize)": ("u64", "usize")}
TT = ENT[:9] * 2 + ["u128", "bool", "bool", "f64", "f32", "char", "W", "Q", "Option<u32>", "Option<NonZeroU16>"] + list(P) * 2
class G:
    def __init__(s, r, fs): s.r, s.fs, s.n = r, fs, 0
    def nom(s, p): s.n += 1; return f"{p}{s.n}"
    def e(s, V, t, d=2, dep=True):
        r = s.r; c = r.random(); v = [x for x, u in V if u == t]
        if t not in ENT and v and c < .5: return r.choice(v)
        if t in ENT:
            autres = [(x, u) for x, u in V if u in ENT or u in ("bool", "char")]; couples = [(x, P[u]) for x, u in V if u in P]
            if d <= 0 or c < .3:
                if v and r.random() < .7: return r.choice(v)
                if couples and r.random() < .5: x, (a, b) = r.choice(couples); i = r.choice([i for i, u in ((0, a), (1, b)) if u != "f64"]); return f"({x}.{i} as {t})"
                if autres and r.random() < .7: x, u = r.choice(autres); return f"({x} as {t})" if u != "char" else f"({x} as u32 as {t})"
                return f"({r.choice([0, 1, 3, 100, 255])}u8 as {t})"
            x, y = s.e(V, t, d - 1, dep), s.e(V, t, d - 1, dep)
            if c < .55: return f"{x}.wrapping_{r.choice(['add', 'sub', 'mul'])}({y})"
            if c < .75: return f"({x} {r.choice('&|^')} {y})"
            if c < .85: return f"{x}.{r.choice(['rotate_left', 'rotate_right', 'wrapping_shl', 'wrapping_shr'])}({s.e(V, 'u32', 0, dep)})"
            if c < .9: return f"({x}.{r.choice(['count_ones', 'leading_zeros', 'trailing_zeros'])}() as {t})"
            if c < .94: return f"(!{x})"
            return f"({s.b(V, d - 1, dep)} as {t})"
        if t == "bool": return s.b(V, d, dep)
        if t in ("f64", "f32"): return f"({s.e(V, r.choice(['i32', 'u8', 'i16']), 1, dep)} as {t} {r.choice('+-*')} {r.choice(['0.5', '-0.0', '3.0'])})"
        if t == "char": return f"(({s.e(V, 'u8', 1, dep)}) as char)"
        if t == "W": return f"W({s.e(V, 'u32', d - 1, dep)})"
        if t == "Q": return f"Q {{ a: {s.e(V, 'u8', d - 1, dep)}, b: {s.e(V, 'u64', d - 1, dep)} }}"
        if t == "Option<u32>": return r.choice(["None", f"Some({s.e(V, 'u32', d - 1, dep)})"])
        if t == "Option<NonZeroU16>": return f"NonZeroU16::new({s.e(V, 'u16', 1, dep)})" if not dep else r.choice(["None", "Some(NonZeroU16::MIN)", "Some(NonZeroU16::MAX)"])
        a, b = P[t]; return f"({s.e(V, a, d - 1, dep)}, {s.e(V, b, d - 1, dep)})"
    def b(s, V, d, dep):
        t = s.r.choice(ENT); v = [x for x, u in V if u == "bool"]
        if v and s.r.random() < .4: return s.r.choice(v)
        return f"({s.e(V, t, d - 1, dep)} {s.r.choice(['<', '<=', '>', '==', '!='])} {s.e(V, t, d - 1, dep)})"
    def appel(s, V, t, M, dep):  # M : ce qui peut être emprunté en modifiable
        L = [f for f in s.fs if f[2] == t]
        if not L: return None
        k, A, _ = s.r.choice(L); args, pris = [], set(); base = lambda x: ".".join(x.split("[")[0].split(".")[:2]) if x[0] == "s" else x.split(".")[0]
        for u in A:  # de gauche à droite : une valeur lue avant d'être empruntée, jamais après
            if u[0] == "&":
                c = [x for x, w in M if w == u[5:] and base(x) not in pris]
                if not c: return None
                x = s.r.choice(c); pris.add(base(x)); args.append(f"&mut {x}")
            else: args.append(s.e([(x, w) for x, w in V if base(x) not in pris], u, 1, dep))
        return f"{'' if dep else 'dep::'}f{k}({', '.join(args)})"
def dep(r, n):
    fs, T = [], []
    for k in range(n):
        g = G(r, fs); A = [r.choice(TT) if r.random() < .85 else "&mut " + r.choice(["u32", "u64", "u8", "(u32, u8)", "(u32, u32)", "(u64, usize)"]) for _ in range(r.randint(1, 4))]; t = r.choice(TT); V = [(f"a{i}" if u[0] != "&" else f"(*a{i})", u if u[0] != "&" else u[5:]) for i, u in enumerate(A)]; L = []
        M = [(x, u) for x, u in V]
        for _ in range(r.randint(0, 3)):
            c = r.random(); u = r.choice(TT)
            if c < .4: n_ = g.nom("v"); L.append(f"let mut {n_}: {u} = {(r.random() < .5 and g.appel(V, u, M, True)) or g.e(V, u)};"); V.append((n_, u)); M.append((n_, u))
            elif c < .75: x, u = r.choice(M); L.append(f"{x} = {(r.random() < .5 and g.appel(V, u, M, True)) or g.e(V, u)};")
            elif c < .9: x, u = r.choice([m for m in M if m[1] in P] or [("", "")]); u and L.append(f"{x}.0 = {g.e(V, P[u][0], 1)};")
            else: n_ = g.nom("t"); u = r.choice(ENT[:9]); L.append(f"let {n_}: [{u}; 3] = [{g.e(V, u, 1)}, {g.e(V, u, 1)}, {g.e(V, u, 0)}]; let [{n_}a, {n_}b, _] = {n_};"); V += [(n_ + "a", u), (n_ + "b", u)]
        T.append(f"#[inline(always)] pub fn f{k}({', '.join(f'mut a{i}: {u}' if u[0] != '&' else f'a{i}: {u}' for i, u in enumerate(A))}) -> {t} {{ {' '.join(L)} {(r.random() < .4 and g.appel(V, t, M, True)) or g.e(V, t)} }}"); fs.append((k, A, t))
    return fs, T
TETE = """#![allow(warnings)]
pub use std::num::NonZeroU16; #[derive(Clone, Copy, Debug, PartialEq)] pub struct W(pub u32); #[derive(Clone, Copy, Debug, PartialEq)] pub struct Q { pub a: u8, pub b: u64 }
"""
def principal(r, fs, n):
    T = ["#![allow(warnings)]\nuse dep::*; use std::hint::black_box as bb;\n#[cold] #[inline(never)] fn gele(x: &mut u64) { *x = x.wrapping_mul(0x5851F42D4C957F2D) | 1; }\n#[inline(never)] fn chaud(x: u64) -> u64 { let t = [x; 30]; bb(&t); x ^ 1 }\nfn h<T: std::fmt::Debug>(a: &mut u64, x: &T) { for b in format!(\"{x:?}\").replace(\"-NaN\", \"NaN\").bytes() { *a = a.rotate_left(5) ^ b as u64; } }\n#[derive(Clone, Copy, Debug)] struct E { a: u32, b: u64, c: (u32, u8), d: (u64, bool), e: u8, f: [u32; 4], g: Option<u32>, w: W, q: Q, i: i64, k: (i8, u64), l: [u64; 3], z: bool, x: (u32, u32), y: (u64, usize) }"]
    CH = [("s.a", "u32"), ("s.b", "u64"), ("s.c", "(u32, u8)"), ("s.c.0", "u32"), ("s.c.1", "u8"), ("s.d", "(u64, bool)"), ("s.e", "u8"), ("s.f[I]", "u32"), ("s.f[J]", "u32"), ("s.g", "Option<u32>"), ("s.w", "W"), ("s.q", "Q"), ("s.q.b", "u64"), ("s.q.a", "u8"), ("s.i", "i64"), ("s.k", "(i8, u64)"), ("s.l[1]", "u64"), ("s.z", "bool"), ("s.w.0", "u32"), ("s.x", "(u32, u32)"), ("s.x", "(u32, u32)"), ("s.x.1", "u32"), ("s.y", "(u64, usize)"), ("s.y", "(u64, usize)"), ("s.y.0", "u64")]
    for i in range(n):
        g = G(r, fs); V = [("p", "u32"), ("m", "u64"), ("k", "u32")] + r.sample(CH, 9); M = [v for v in V if v[0] not in ("p", "k")]; L = []
        for _ in range(r.randint(3, 9)):
            c = r.random(); k, A, t = r.choice(fs)
            if c < .45: n_ = g.nom("v"); L.append(f"let mut {n_}: {t} = {g.appel(V, t, M, False) or g.e(V, t, 2, False)};"); V.append((n_, t)); M.append((n_, t))
            elif c < .8:
                x, t = r.choice(M); L.append(f"{x} = {g.appel(V, t, M, False) or g.e(V, t, 2, False)};")
            elif c < .88: L.append("gele(&mut m);")
            elif c < .94: n_ = g.nom("c"); L.append(f"let {n_}: bool = {g.appel(V, 'bool', M, False) or g.b(V, 1, False)}; if {n_} {{ m ^= chaud(k as u64); }}"); V.append((n_, "bool"))
            else: L.append(f"if {g.b(V, 1, False)} {{ continue; }}")
            L = [l.replace("[I]", "[(k & 3) as usize]").replace("[J]", "[(p & 3) as usize]") for l in L]
        T.append(f"#[inline(never)] fn g{i}(p: u32, mut m: u64, {'s: &mut E' if i & 1 else 'mut s: E'}) -> u64 {{ let mut r = 1u64; for k in 0..(p % 5 + 1) {{ {' '.join(L)} " + " ".join(f"h(&mut r, &{x});" for x, _ in V if x[0] in "vcm").replace("[I]", "[(k & 3) as usize]") + " } h(&mut r, &" + ("*s" if i & 1 else "s") + "); r ^ m }")
    T.append("fn main() { " + " ".join(f"{{ let mut t = 0u64; for p in 0..14u32 {{ let z = (p as u64).wrapping_mul(0x9E3779B97F4A7C15); let mut s = E {{ a: z as u32, b: !z, c: (p, z as u8), d: (z >> 3, p & 1 == 0), e: p as u8 * 19, f: [p, 1, z as u32, 9], g: if p & 2 == 0 {{ None }} else {{ Some(p) }}, w: W(!p), q: Q {{ a: z as u8, b: z }}, i: -(p as i64), k: (p as i8, z), l: [z, 2, 3], z: p & 3 == 1, x: (p, !p), y: (z, p as usize) }}; t = t.rotate_left(9) ^ g{i}(p, z, {'&mut s' if i & 1 else 's'}); h(&mut t, &s); }} println!(\"g{i} {{t:x}}\"); }}" for i in range(n)) + " }"); return "\n".join(T)
def construit(d, v, da):
    t, _, x = v.partition(":"); w = f"{d}/" + re.sub(r"\W", "", v) + da; os.makedirs(w); e = {**os.environ, "CD_TORTURE": x, "RELECTURE": x, "RUSTC_WRAPPER": ""}; c = [f"{R}/tc/{t}/bin/rustc", "--edition=2024", "-Clinker-features=-lld", "-Cdebuginfo=0", f"-Cdebug-assertions={da}"]
    for y in (["--crate-type=rlib", "--crate-name=dep", "-o", w + "/libdep.rlib", d + "/dep.rs"], ["--crate-name=m", "--extern", f"dep={w}/libdep.rlib", "-Coverflow-checks=off", "-o", w + "/m", d + "/m.rs"]):
        q = subprocess.run(c + y, env=e, capture_output=True, text=True, errors="replace")
        if q.returncode: return "REFUS " + "\n".join(l for l in q.stderr.splitlines() if l.startswith("error") or "-->" in l or "panicked" in l)[:900], 0
    if ("cranelift" in subprocess.run(["readelf", "-p", ".comment", w + "/m"], capture_output=True, text=True).stdout.lower()) != (t != "1.100.1"): return "REFUS pas le moteur attendu", 0
    restent = len(re.findall(r"call .*3dep\d*f\d+|call .*dep2?f\d+", subprocess.run(["objdump", "-d", "--no-show-raw-insn", w + "/m"], capture_output=True, text=True).stdout))
    try: q = subprocess.run([w + "/m"], capture_output=True, text=True, timeout=60, errors="replace")
    except subprocess.TimeoutExpired: return "ne finit pas", 0
    shutil.rmtree(w); return q.stdout + (f"code {q.returncode} {q.stderr[-200:]}" if q.returncode else ""), restent
mal = {v: [0, 0, ""] for v in o.v}; refus = appels = 0
with cf.ThreadPoolExecutor(o.j) as x:
    F = []
    for g in range(o.g * 1000, o.g * 1000 + o.n):
        r = random.Random(g); d = f"{S}/{g}"; os.makedirs(d); fs, D = dep(r, 40); M = principal(r, fs, o.f); open(d + "/dep.rs", "w").write(TETE + "\n".join(D)); open(d + "/m.rs", "w").write(M); da = "on" if g & 1 else "off"; appels += len(re.findall(r"dep::f\d+\(", M)); F.append((g, d, {v: x.submit(construit, d, v, da) for v in ["1.100.1"] + o.v}))
    for g, d, L in F:
        ref, _ = L["1.100.1"].result()
        if ref.startswith("REFUS"): refus += 1; refus < 3 and print(f"graine {g} refusée par l'officiel : {chr(10).join(ref.splitlines()[:8])}")
        mauvais = False
        for v in o.v:
            s, n = L[v].result(); mal[v][1] += n
            if not ref.startswith("REFUS") and s != ref: mauvais = True; mal[v][0] += 1; mal[v][2] = mal[v][2] or f"{d} : " + next((f"{p} | {q}" for p, q in zip(ref.splitlines(), s.splitlines() + [""] * 99) if p != q), s[:300])[:500]
        if not mauvais and not o.garde and not (ref.startswith("REFUS") and refus < 2): shutil.rmtree(d)
print(f"{o.n} programmes ({refus} refusés), {(o.n - refus) * o.f} fonctions × 14 appels, {appels} appels à des #[inline(always)] d'une autre crate")
for v in o.v: print(f"  {v} : {mal[v][0]} programmes avec un écart ; {mal[v][1]} appels pas fondus {mal[v][2]}")
