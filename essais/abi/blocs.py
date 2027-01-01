#!/usr/bin/env python3
"""blocs.py [-n programmes] [-g graine] [-f fonctions] [-j N] chaîne:réglage… : programmes au hasard faits de branches, de boucles, de match, d'appels froids et chauds, de paniques rattrapées et de valeurs relues d'un bloc à l'autre.
Référence : l'officiel. Chaque chaîne doit donner la même sortie. """
import argparse, concurrent.futures as cf, os, random, shutil, subprocess, sys, tempfile
R = os.path.expanduser("~/.cache/rustc-rapide"); a = argparse.ArgumentParser(); a.add_argument("v", nargs="+"); a.add_argument("-n", type=int, default=6); a.add_argument("-g", type=int, default=1); a.add_argument("-f", type=int, default=40); a.add_argument("-j", type=int, default=6); o = a.parse_args(); S = tempfile.mkdtemp(prefix="blocs-")
ENT = "u8 i8 u16 i16 u32 i32 u64 i64 usize u128 i128".split(); POIDS = [3, 2, 2, 1, 5, 3, 4, 3, 3, 1, 1]
class F:
    def __init__(s, r, i): s.r, s.i, s.n, s.budget = r, i, 0, r.randint(8, 30)
    def nom(s, p="v"): s.n += 1; return f"{p}{s.n}"
    def t(s): return s.r.choices(ENT, POIDS)[0]
    def var(s, V, t): c = [v for v in V if v[1] == t]; return s.r.choice(c)[0] if c else None
    def e(s, V, t, d=2):
        r = s.r; v = s.var(V, t); c = r.random()
        if d == 0 or c < .35:
            if v and r.random() < .8: return v
            w = r.choice([v for v in V if v[1] in ENT] or [None])
            return f"({w[0]} as {t})" if w and r.random() < .6 else (f"({r.choice([0, 1, 2, 7, 100])} as {t})" if r.random() < .7 else f"{t}::{r.choice(['MAX', 'MIN'])}")
        x, y = s.e(V, t, d - 1), s.e(V, t, d - 1)
        if c < .6: return f"{x}.wrapping_{r.choice(['add', 'sub', 'mul'])}({y})"
        if c < .68: return f"({x} {r.choice('+-*')} {y})"  # peut paniquer
        if c < .78: return f"({x} {r.choice('&|^')} {y})"
        if c < .84: return f"{x}.{r.choice(['wrapping_shl', 'wrapping_shr', 'rotate_left'])}({s.e(V, 'u32', d - 1)})"
        if c < .88: return f"({x} / ({y} | 1))" if t[0] == "u" else f"{x}.wrapping_div({y} | 1)"
        if c < .92: return f"{x}.{r.choice(['max', 'min'])}({y})"
        if c < .96: return f"(if {s.b(V, d - 1)} {{ {x} }} else {{ {y} }})"
        return f"({r.choice(['chaud', 'gele'])}(s, {x} as u64) as {t})"
    def b(s, V, d=2):
        r = s.r; v = s.var(V, "bool"); c = r.random()
        if v and c < .4: return v if r.random() < .7 else f"!{v}"
        if d == 0: return v or r.choice(["true", "p3"])
        t = s.t()
        if c < .75: return f"({s.e(V, t, d - 1)} {r.choice(['<', '<=', '>', '>=', '==', '!='])} {s.e(V, t, d - 1)})"
        if c < .82: return f"({s.fl(V)} {r.choice(['<', '<=', '>', '>=', '==', '!='])} {s.fl(V)})"
        if c < .88: return f"{s.fl(V)}.is_nan()"
        if c < .93 and s.var(V, "Option<u32>"): return f"{s.var(V, 'Option<u32>')}.is_{r.choice(['some', 'none'])}()"
        return f"({s.b(V, d - 1)} {r.choice(['&', '|', '^', '&&', '||'])} {s.b(V, d - 1)})"
    def fl(s, V): return s.var(V, "f64") or s.r.choice(["0.0f64", "(-0.0f64)", "f64::NAN", "1.5f64"])
    def bloc(s, V, prof, boucle):
        r = s.r; V = list(V); L = []
        for _ in range(r.randint(1, 5)):
            if s.budget <= 0: break
            s.budget -= 1; c = r.random(); t = s.t()
            if c < .22:  # le motif du défaut 1 : une condition nommée, testée tout de suite ou non, relue plus loin
                n = s.nom("c"); L.append(f"let mut {n}: bool = {s.b(V)};"); V.append((n, "bool"))
                if r.random() < .7: L.append(f"if {n} {{ {s.bloc(V, prof + 1, boucle)} }}" + (f" else {{ {s.bloc(V, prof + 1, boucle)} }}" if r.random() < .4 else ""))
            elif c < .36: n = s.nom(); L.append(f"let mut {n}: {t} = {s.e(V, t)};"); V.append((n, t))
            elif c < .46:
                n, m = s.nom(), s.nom("c"); L.append(f"let (mut {n}, mut {m}) = {s.e(V, t, 1)}.overflowing_{r.choice(['add', 'sub', 'mul'])}({s.e(V, t, 1)});"); V += [(n, t), (m, "bool")]
                if r.random() < .6: L.append(f"if {m} {{ {s.bloc(V, prof + 1, boucle)} }}")
            elif c < .54: n = s.nom("o"); L.append(f"let mut {n}: Option<u32> = {r.choice([f'{s.e(V, chr(117) + str(32), 1)}.checked_{r.choice([chr(97) + chr(100) * 2, chr(115) + chr(117) + chr(98)])}({s.e(V, chr(117) + str(32), 1)})', f'if {s.b(V)} {{ Some({s.e(V, chr(117) + str(32), 1)}) }} else {{ None }}'])};"); V.append((n, "Option<u32>"))
            elif c < .60: n = s.nom("f"); L.append(f"let mut {n}: f64 = {r.choice([f'{s.e(V, t, 1)} as f64', f'{s.fl(V)} * {s.fl(V)} - 1.0', f'{s.fl(V)}.max({s.fl(V)})'])};"); V.append((n, "f64"))
            elif c < .72:  # écrire une variable, parfois par son adresse
                W = [v for v in V if v[0][0] != "p"]
                if W:
                    n, u = r.choice(W); x = s.b(V) if u == "bool" else s.fl(V) if u == "f64" else (s.var(V, u) if u[0] == "O" else s.e(V, u))
                    L.append(f"{n} = {x};" if r.random() < .8 or u not in ENT else f"{{ let w = {x}; ecrit(&mut {n}, w); }}")
            elif c < .80: L.append(f"{r.choice(['gele', 'gele', 'chaud'])}(s, {s.e(V, 'u64', 1)});")
            elif c < .88 and prof < 3: k = s.nom("k"); L.append(f"for {k} in 0..{r.randint(1, 5)}u32 {{ {s.bloc(V + [('p' + k, 'u32')], prof + 1, True).replace('p' + k, k)} }}")
            elif c < .94 and prof < 3:
                q = s.var(V, "Option<u32>"); x = s.nom("x")
                if q and r.random() < .6: L.append(f"if let Some({x}) = {q} {{ {s.bloc(V + [(x, 'u32')], prof + 1, boucle).replace(f'ecrit(&mut {x},', f'rien({x},') if False else s.bloc(V, prof + 1, boucle)} h ^= {x} as u64; }}")
                else: L.append(f"match {s.e(V, 'u8', 1)} {{ 0 => {{ {s.bloc(V, prof + 1, boucle)} }} 1..=9 => {{ {s.bloc(V, prof + 1, boucle)} }} _ if {s.b(V, 1)} => {{ {s.bloc(V, prof + 1, boucle)} }} _ => {{ {s.bloc(V, prof + 1, boucle)} }} }}")
            elif boucle and c < .97: L.append(f"if {s.b(V)} {{ {r.choice(['break', 'continue'])}; }}")
            elif prof > 0: L.append(f"if {s.b(V)} {{ return h; }}")
        for n, u in r.sample(V, min(len(V), r.randint(1, 4))) if prof else V: L.append(f"h = h.rotate_left(7) ^ {f'({n} as u64)' if u in ENT or u == 'bool' else f'{n}.to_bits().min(0x7ff8 << 48)' if u == 'f64' else f'{n}.map_or(9, |x| x as u64)'};")
        return " ".join(L)
    def texte(s): return f"#[inline(never)] fn g{s.i}(p0: u32, p1: i64, p2: u8, p3: bool, s: &std::cell::Cell<u64>) -> u64 {{ let mut h = 0u64; let _g = Garde(p0);\n{s.bloc([('p0', 'u32'), ('p1', 'i64'), ('p2', 'u8'), ('p3', 'bool')], 0, False)}\nh }}"
def programme(g):
    r = random.Random(g); return """#![allow(warnings)]
use std::hint::black_box as bb; use std::panic::*;
static mut D: u64 = 0; struct Garde(u32); impl Drop for Garde { fn drop(&mut self) { unsafe { D = D.rotate_left(3) ^ self.0 as u64 } } }
#[cold] #[inline(never)] fn gele(s: &std::cell::Cell<u64>, x: u64) -> u64 { s.set(s.get().wrapping_mul(0x5851F42D4C957F2D).wrapping_add(x | 1)); s.get() >> 7 }
#[inline(never)] fn chaud(s: &std::cell::Cell<u64>, x: u64) -> u64 { s.set(s.get() ^ x.rotate_left(9)); let t = [x; 24]; bb(&t); s.get().wrapping_add(t[3]) }
#[inline(never)] fn ecrit<T>(p: &mut T, x: T) { *p = x; }
""" + "\n".join(F(r, i).texte() for i in range(o.f)) + "\nfn main() { set_hook(Box::new(|_| {})); let s = std::cell::Cell::new(5u64);\n" + "\n".join(f"let mut q = (0u64, 0u32); for i in 0..60u32 {{ let y = s.get(); match catch_unwind(AssertUnwindSafe(|| g{i}(if i % 3 == 0 {{ i }} else {{ y as u32 }}, [0, -1, i64::MAX, y as i64][i as usize % 4], (y >> 20) as u8 >> (i % 8), i & 1 == 1, &s))) {{ Ok(v) => q.0 = q.0.rotate_left(5) ^ v, Err(_) => q.1 += 1 }} chaud(&s, i as u64); }} println!(\"g{i} {{q:?}} {{:x}} {{:x}}\", s.get(), unsafe {{ D }});" for i in range(o.f)) + "\n}\n"
def construit(d, v):
    t, _, x = v.partition(":"); b = f"{d}/{v.replace(':', '_').replace(',', '_').replace('=', '')}"
    q = subprocess.run([f"{R}/tc/{t}/bin/rustc", "--edition=2024", "-Cdebug-assertions=on", "-Aarithmetic_overflow", "-Aunconditional_panic", "-Clinker-features=-lld", "--crate-name", "m", "-o", b, "m.rs"], cwd=d, env={**os.environ, "RELECTURE": x, "RUSTC_WRAPPER": ""}, capture_output=True, text=True, errors="replace")
    if q.returncode: return v, f"rustc {q.returncode}\n" + q.stderr[-60000:]
    if ("cranelift" in subprocess.run(["readelf", "-p", ".comment", b], capture_output=True, text=True).stdout.lower()) != (t != "1.100.1"): return v, "pas le moteur attendu"
    try: q = subprocess.run([b], capture_output=True, text=True, timeout=60, errors="replace")
    except subprocess.TimeoutExpired: return v, "ne finit pas"
    os.remove(b); return v, q.stdout + (f"code {q.returncode} {q.stderr[-200:]}" if q.returncode else "")
V = ["1.100.1"] + o.v; mal = {v: [0, 0, ""] for v in V}; refus = 0
with cf.ThreadPoolExecutor(o.j) as x:
    P = []
    for g in range(o.g * 1000, o.g * 1000 + o.n): d = f"{S}/{g}"; os.makedirs(d); open(d + "/m.rs", "w").write(programme(g)); P.append((g, d, [x.submit(construit, d, v) for v in V]))
    for g, d, L in P:
        s = dict(f.result() for f in L); ref = s["1.100.1"]; garde = False
        if ref.startswith("rustc"): refus += 1; refus < 3 and print(f"graine {g} : l'officiel refuse : {[l for l in ref.splitlines() if l.startswith("error")][:2]}"); shutil.rmtree(d); continue
        for v in o.v:
            e = [(x, y) for x, y in zip(ref.splitlines(), s[v].splitlines() + [""] * o.f) if x != y]
            if e: mal[v][0] += 1; mal[v][1] += len(e); mal[v][2] = mal[v][2] or f"{d}/m.rs : {e[0][0][:90]} | {e[0][1][:90]}"; garde = True
        if not garde: shutil.rmtree(d)
print(f"{o.n} programmes, {o.n * o.f} fonctions × 60 appels, {refus} refusés par l'officiel")
for v in o.v: print(f"  {v} : {mal[v][0]} programmes avec un écart {mal[v][2]}")
