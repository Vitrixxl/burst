#!/usr/bin/env python3
"""motifs.py <chaîne> [-n programmes] [-j N] [-g graine] [-f fonctions] [--garde] : le générateur en une passe, motif par motif.
Des fonctions tirées au hasard, faites d'opérations directes (fonctions intrinsèques, donc aucun appel : tout reste dans la fonction), appelées avec des valeurs au bord de chaque type.
Opérandes en registre, derrière un pointeur, dans une variable dont l'adresse est prise (relue et modifiée par l'un et l'autre nom), dans un tableau, ou constants, à gauche comme à droite ; dépassements lus tout de suite, plus tard ou jamais ;
valeurs étroites étendues après un calcul, une écriture ou un saut ; décalages, rotations, nombre de bits à 1 ; beaucoup de valeurs vivantes ; avec ou sans appel au milieu ; arguments sur la pile.
Et, pour deux fonctions sur cinq (-p), des lectures d'une case de la pile dont un registre a déjà le contenu, suivies de ce qui réécrit les registres ou la case avant que la valeur serve :
division, décalage par une variable, multiplication longue, appel, appel qui panique (ce que voit alors un Drop compte aussi), opération atomique, table de sauts, trop de valeurs vivantes, écriture plus étroite, plus large ou à cheval.
Même résultat exigé de LLVM, du générateur en une passe et de Cranelift seul. Compte les fonctions qui échappent au premier : il en faut 0, sinon l'essai ne prouve rien."""
import argparse, concurrent.futures as cf, os, random, re, shutil, subprocess, sys, tempfile
R = os.path.expanduser("~/.cache/rustc-rapide"); a = argparse.ArgumentParser(); a.add_argument("tc"); a.add_argument("-n", type=int, default=20); a.add_argument("-j", type=int, default=4); a.add_argument("-g", type=int, default=1); a.add_argument("-f", type=int, default=120); a.add_argument("--128", dest="large", action="store_true", help="aussi u128 et i128"); a.add_argument("--garde", action="store_true"); a.add_argument("-p", type=float, default=.4, help="part des fonctions qui visent les valeurs partagées"); a.add_argument("--court", action="store_true", help="LLVM et le générateur en une passe seulement, arrêt au premier écart"); o = a.parse_args()
ENT = "u8 i8 u16 i16 u32 i32 u64 i64 usize isize".split() + (["u128", "i128"] if o.large else []); bits = lambda t: 64 if "size" in t else int(t[1:]); S = tempfile.mkdtemp(prefix="motifs-")
def bord(t, r):
    b = bits(t); v = r.choice([0, 1, 2, 3, 4, 8, 127, 128, 255, 256, (1 << (b - 1)) - 1, 1 << (b - 1), (1 << b) - 1, (1 << b) - 2, 1 << (b // 2), (1 << (b // 2)) - 1, 1 << r.randrange(b), r.getrandbits(b), r.getrandbits(max(1, b // 2)), r.getrandbits(4)]) & ((1 << b) - 1)
    return v - (1 << b) if t[0] == "i" and v >> (b - 1) else v
def lit(t, r): v = bord(t, r); return f"({v}{t})" if v != -(1 << (bits(t) - 1)) else f"{t}::MIN"
class F:
    def __init__(s, r, i):
        s.r = r; s.i = i; s.n = 0; s.v = []; s.c = []; s.froid = r.random() < .5; s.appels = r.random() < .3; s.panique = r.random() < .25; s.boucles = 0
        s.par = [(f"a{k}", r.choice(ENT)) for k in range(r.choice([1, 2, 2, 3, 3, 4, 6, 9]))]; s.ref = [(f"p{k}", r.choice(ENT)) for k in range(r.choice([0, 1, 1, 2]))]; s.tab = [(f"t{k}", r.choice(ENT)) for k in range(r.choice([0, 0, 1]))]
    def src(s, t):
        r = s.r; c = [n for n, u in s.par if u == t] + [f"(*{n})" for n, u in s.ref if u == t] + [n for n, u, _ in s.v if u == t] * 2 + [f"(*{q})" for n, u, q in s.v if u == t and q]
        c += [f"{n}[({s.petit()} as usize) & 7]" for n, u in s.tab if u == t]
        if c and r.random() < .7: return r.choice(c)
        x = s.par + [(f"(*{n})", u) for n, u in s.ref] + [(n, u) for n, u, _ in s.v]; n, u = r.choice(x); return lit(t, r) if r.random() < .35 else f"({n} as {t})"
    def petit(s): n, u = s.r.choice(s.par); return n
    def e(s, t, p=0):
        r = s.r
        if p > 3 or r.random() < .2: u = r.choice(ENT); return s.src(t) if t != "bool" else f"({s.src(u)} {r.choice(['==', '<', '>='])} {s.src(u)})"
        q = lambda u=t: s.e(u, p + 1); c = r.random(); u = r.choice(ENT); b = bits(t) if t != "bool" else 1
        if t == "bool":
            if s.c and r.random() < .3: return r.choice(s.c)
            if c < .5: return f"({q(u)} {r.choice(['==', '!=', '<', '>', '<=', '>='])} {q(u)})"
            if c < .7 and "128" not in u: return f"(ctpop({q(nonsigne(u))}) {r.choice(['==', '!=', '==', '<'])} {r.choice([1, 1, 1, 0, 2])})"
            if c < .85: return f"{{ let (_, o) = {r.choice(['add', 'sub', 'mul'])}_with_overflow({q(u)}, {q(u)}); o }}" if "128" not in u or r.random() < .9 else q()
            if c < .95: return f"({q()} {r.choice(['&', '|', '^'])} {q()})"
            return f"(!{q()})"
        if c < .22: return f"wrapping_{r.choice(['add', 'sub', 'mul', 'add', 'sub'])}({q()}, {q()})"
        if c < .32: return f"({q()} {r.choice('&|^')} {q()})"
        if c < .50: return f"({q(u)} as {t})"
        if c < .60: k = r.choice(['add', 'sub', 'mul']); s.n += 1; n = s.n; return f"{{ let (x{n}, o{n}) = {k}_with_overflow({q()}, {q()}); " + r.choice([f"if o{n} {{ {q()} }} else {{ x{n} }}", f"wrapping_add(x{n}, o{n} as {t})", f"if {q('bool')} {{ x{n} }} else {{ o{n} as {t} }}", f"x{n}", f"{{ let y{n} = {q()}; if o{n} {{ y{n} }} else {{ wrapping_sub(x{n}, y{n}) }} }}"]) + " }"
        if c < .68: k = r.choice([str(r.randrange(b)), str(r.choice([1, 2, 3])), f"({s.petit()} as u32 & {b - 1})", f"({q(u)} & {(b - 1) & ((1 << (bits(u) - 1)) - 1)})"]); return f"unsafe {{ unchecked_{r.choice(['shl', 'shr', 'shr'])}({q()}, {k}) }}"
        if c < .72 and "128" not in t: k = r.choice([str(r.randrange(b)), f"({s.petit()} as u32)"]); return f"(rotate_{r.choice(['left', 'right'])}({q(nonsigne(t))}, {k}) as {t})"
        if c < .77 and "128" not in u: return f"(ctpop({q(nonsigne(u))}) as {t})"
        if c < .88: return f"(if {q('bool')} {{ {q()} }} else {{ {q()} }})"
        if c < .90: return f"({q('bool')} as {t})"
        if c < .935:  # des valeurs voisines ou non : sauts, tables, comparaison à zéro
            vs = sorted({bord(u, r) for _ in range(r.randint(1, 5))} | ({v for v in range(r.randint(0, 9))} if r.random() < .3 else set())); return f"(match {q(u)} {{ {', '.join(f'{v}{u} => {s.src(t)}' if v >= 0 else f'{v}{u} => {s.src(t)}' for v in vs)}, _ => {q()} }})"
        if c < .96 and s.panique: return f"({q()} {r.choice('+-*')} {q()})"
        if s.appels: return f"id_{t}({q()})"
        return f"({r.choice('!-') if t[0] == 'i' and s.panique else '!'}{q()})"
    def bloc(s, d, n):
        r = s.r; L = []; garde = list(s.v); conds = list(s.c)
        for _ in range(n):
            if s.froid and r.random() < .3: L.append(f"gele({s.e('u64', 2)});")
            if r.random() < .25:  # une condition nommée, testée ou non, relue plus loin, et souvent après un bloc froid
                s.n += 1; k = s.n; u = r.choice(ENT); L.append(f"let (x{k}, mut c{k}) = {r.choice(['add', 'sub', 'mul'])}_with_overflow({s.e(u, 2)}, {s.e(u, 2)});" if r.random() < .25 else f"let mut c{k}: bool = {s.e('bool', 1)};"); s.c.append(f"c{k}")
                if r.random() < .7: L.append(f"if c{k} {{ {r.choice(['gele(1);', ''])}\n{s.bloc(d + 1, r.randint(0, 2)) if d < 2 else ''}\n}}" + (f" else {{ {r.choice(['gele(2);', ''])} }}" if r.random() < .3 else ""))
                if r.random() < .15: L.append(f"c{k} = {s.e('bool', 2)};")
            if r.random() < .08:  # un nombre de bits à 1, comparé à 1 (comme is_power_of_two) et relu plus loin
                s.n += 1; k = s.n; u = nonsigne(r.choice([t for t in ENT if "128" not in t])); L.append(f"let mut nb{k}: u32 = ctpop({s.e(u, 2)}); if nb{k} {r.choice(['==', '!='])} 1 {{ {r.choice(['gele(5);', ''])} }}"); s.v.append((f"nb{k}", "u32", None))
            c = r.random(); s.n += 1; k = s.n; t = r.choice(ENT); w = [(x, u, q) for x, u, q in s.v if q != "fixe"]
            e = [(x, y) for x, u, q in w for y, v, z in w if x != y and u == v and not q and not z]
            if d and e and r.random() < .35:  # échange : les arguments du bloc d'après se lisent l'un l'autre
                x, y = r.choice(e); z = r.choice([b for a, b in e if a == x]); L.append(f"let e{k} = {x}; {x} = {y}; " + (f"{y} = {z}; {z} = e{k};" if z != y else f"{y} = e{k};")); continue
            if c < .45 or not w:
                adr = r.random() < .5; x = s.e(t); L.append(f"let mut v{k}: {t} = {x};" + (f" let q{k} = &raw mut v{k};" if adr else "")); s.v.append((f"v{k}", t, f"q{k}" if adr else None))
            elif c < .75: x, u, q = r.choice(w); L.append(f"{x if not q or r.random() < .5 else '*' + q} = {s.e(u)};")
            elif c < .88 and d < 2: L.append(f"if {s.e('bool', 1)} {{\n{s.bloc(d + 1, r.randint(1, 3))}\n}} else {{\n{s.bloc(d + 1, r.randint(0, 2))}\n}}")
            elif d < 2 and s.boucles < 2: s.boucles += 1; L.append(f"let mut i{k} = 0u8; while i{k} < {r.randint(1, 5)} {{ i{k} = wrapping_add(i{k}, 1);\n{s.bloc(d + 1, r.randint(1, 3))}\n}}")
        h = [x for x in s.v if x not in garde] if d else s.v
        for x, u, q in h: L.append(f"h = wrapping_add(rotate_left(h, 7) ^ ({x} as u64), 0x9E37);" if "128" not in u else f"h = wrapping_add(rotate_left(h, 7) ^ ({x} as u64) ^ (unsafe {{ unchecked_shr({x}, 64u32) }} as u64), 0x9E37);")
        for x in (s.c[len(conds):] if d else s.c): L.append(f"h = wrapping_add(rotate_left(h, 3), {x} as u64);")
        s.v = garde; s.c = conds; return "\n".join(L)
    def texte(s):
        corps = s.bloc(0, s.r.choice([1, 2, 3, 5, 9, 16])); p = ", ".join([f"{n}: {t}" for n, t in s.par] + [f"{n}: &{t}" for n, t in s.ref] + [f"{n}: &[{t}; 8]" for n, t in s.tab])
        if s.r.random() < .25: t = s.r.choice(ENT); corps = ""; f = f"#[inline(never)] fn g{s.i}({p}) -> {t} {{ unsafe {{ {s.e(t)} }} }}"; fin = " as u64"  # une seule expression : souvent sans pile du tout
        elif s.r.random() < .1: f = f"#[inline(never)] fn g{s.i}({p}) -> bool {{ unsafe {{ {s.e('bool')} }} }}"; fin = " as u64"
        else: f = f"#[inline(never)] fn g{s.i}({p}) -> u64 {{ unsafe {{ let mut h = 0u64;\n{corps}\nh }} }}"; fin = ""
        arg = ", ".join([f"{t}::tire(r)" for _, t in s.par] + [f"&{t}::tire(r)" for _, t in s.ref] + [f"&std::array::from_fn(|_| {t}::tire(r))" for _, t in s.tab])
        return f, f"    passe(\"g{s.i}\", |r| g{s.i}({arg}){fin});"
def w_(n, r, j): return f"w{n}_{r.randrange(j)}"
class P(F):
    """Une valeur lue sur la pile alors qu'un registre l'a déjà, puis ce qui change ce registre ou la pile, puis seulement son usage."""
    def __init__(s, r, i): super().__init__(r, i); s.par += [(f"b{k}", r.choice(ENT)) for k in range(2)]; s.cases = []; s.appels = r.random() < .5; s.garde = s.appels and r.random() < .6
    def lit(s, t=None):
        x, u = s.r.choice([c for c in s.cases if c[1] == t] or s.cases); return x if t in (None, u) else f"({x} as {t})"
    def simple(s, t): return s.lit(t) if s.r.random() < .35 else s.src(t) if s.r.random() < .8 else s.e(t, 3)
    def derange(s, t, p=0):
        r = s.r; c = r.random(); b = bits(t); q = lambda: s.simple(t); pos = lambda x: x if t[0] == "u" else f"(({x}) & {t}::MAX)"
        if c < .16: return f"unchecked_{r.choice(['div', 'rem'])}({pos(q())}, {pos(q())} | 1)"
        if c < .30: return f"unchecked_{r.choice(['shl', 'shr'])}({q()}, {r.choice([f'({s.simple("u32")} & {b - 1})', f'({s.simple(t)} & {min(b - 1, 127)})'])})"
        if c < .36 and b < 128: return f"(rotate_{r.choice(['left', 'right'])}({s.simple(nonsigne(t))}, {s.simple('u32')}) as {t})"
        if c < .46: s.n += 1; n = s.n; return f"{{ let (x{n}, o{n}) = mul_with_overflow({q()}, {q()}); if o{n} {{ {q()} }} else {{ x{n} }} }}"
        if c < .58 and s.appels: return f"id_{t}({q()})"
        if c < .68 and s.appels: u = r.choice(ENT); return f"boum_{t}({q()}, {s.simple(u)} == {lit(u, r)})"
        if c < .78: x, u = r.choice(s.cases); return f"{{ {x} = {s.simple(u)}; {q()} }}"  # la case change entre la lecture et l'usage
        if c < .84 and b < 128: x, u, a = r.choice(s.atom); return f"(atomic_{r.choice(['xadd', 'xsub', 'xor', 'and', 'or'])}::<{u}, {u}, {{ AtomicOrdering::SeqCst }}>({a}, {s.simple(u)}) as {t})" if r.random() < .7 else f"(atomic_cxchg::<{u}, {{ AtomicOrdering::SeqCst }}, {{ AtomicOrdering::SeqCst }}>({a}, {s.simple(u)}, {s.simple(u)}).0 as {t})"
        if c < .88: return f"(match {s.simple('u8')} & 7 {{ {', '.join(f'{k} => {q()}' for k in range(r.randint(3, 7)))}, _ => {q()} }})"
        if c < .92 and not p: return f"(if {s.simple(t)} {r.choice(['<', '==', '>='])} {s.derange(t, 1)} {{ {q()} }} else {{ {q()} }})"
        if r.random() < .6: return s.pleins(t)
        s.n += 1; n = s.n; k = r.randint(8, 18); return "{ " + " ".join(f"let w{n}_{j} = wrapping_{r.choice(['add', 'sub', 'mul'])}({q()}, {j + 1});" for j in range(k)) + " " + f"w{n}_0" + "".join(f" ^ w{n}_{j}" for j in range(1, k)) + " }"  # plus de valeurs que de registres
    def pleins(s, t):
        """Tous les registres pris : l'autre opérande doit en chasser un, et ce ne doit pas être celui de la valeur partagée."""
        r = s.r; x, u = r.choice(s.cases); y = r.choice([c for c, v in s.cases if v == u]); s.n += 1; n = s.n; k = r.randint(6, 12); w = lambda: f"w{n}_{r.randrange(k)}"; L = []
        for j in range(k): L.append(f"let w{n}_{j} = wrapping_{r.choice(['add', 'sub', 'mul'])}({s.simple(u) if j < 2 or r.random() < .4 else w_(n, r, j)}, {j + 1});")
        L.append(f"let mut m{n}: {u} = 0;")
        for _ in range(r.randint(2, 6)):
            c, d = r.choice([(x, y), (x, x), (y, x)]); L.append(r.choice([f"{c} = {w()};", f"{c} = {w()}; m{n} = wrapping_{r.choice(['add', 'sub', 'mul'])}({w()}, {d});", f"m{n} = {w()} {r.choice('&|^')} {d};", f"m{n} = wrapping_add(m{n}, ({w()} {r.choice(['<', '==', '>='])} {d}) as {u});", f"m{n} = wrapping_sub({d}, {w()});"])); L.append(f"m{n} = m{n} ^ {w()};" if r.random() < .5 else f"m{n} = wrapping_mul({w()}, m{n});")
        return "{ " + " ".join(L) + f" (m{n} ^ " + " ^ ".join(f"w{n}_{j}" for j in range(k)) + f") as {t} }}"
    def cheval(s, t):
        """Une case, puis une partie d'elle, ou plus qu'elle, puis la case relue."""
        r = s.r; L = [(f"z.{c}.{k}", ("u" if k % 2 == 0 else "i") + str(8 * n), k * n, n) for c, n in (("q", 8), ("d", 4), ("m", 2), ("o", 1)) for k in range(16 // n)]
        x, u, d, n = r.choice(L[:14]); y, v, _, _ = r.choice([c for c in L if c[2] < d + n and d < c[2] + c[3] and (c[2], c[3]) != (d, n)]); s.n += 1
        return f"{{ {x} = {s.simple(u)}; {y} = {s.simple(v)}; {r.choice([f'({x} as {t})', f'wrapping_add({x} as {t}, {s.derange(t)})'])} }}"
    def usage(s, t):
        r = s.r
        if r.random() < .12: return s.cheval(t)
        l = s.lit(t); d = s.derange(t); c = r.random()
        if c < .3: return f"wrapping_{r.choice(['add', 'sub', 'mul'])}({l}, {d})"
        if c < .45: return f"wrapping_{r.choice(['add', 'sub'])}({d}, {l})"
        if c < .55: return f"({l} {r.choice('&|^')} {d})"
        if c < .65: return f"(({l} {r.choice(['<', '>=', '==', '!='])} {d}) as {t})"
        if c < .8: s.n += 1; n = s.n; return f"{{ let (x{n}, y{n}) = ({l}, {d}); wrapping_add(x{n}, y{n}) ^ x{n} }}"
        if c < .9: s.n += 1; n = s.n; return f"{{ let x{n} = {l}; let y{n} = {s.lit()} as {t}; let z{n} = {d}; wrapping_sub(x{n} ^ z{n}, y{n}) }}"
        return f"(if {d} {r.choice(['<', '=='])} {l} {{ {s.lit(t)} }} else {{ {s.simple(t)} }})"
    def texte(s):
        r = s.r; L = ["let mut z = Z { q: Q(%s, %s) };" % (s.src("u64"), s.src("i64"))]
        if s.garde: L.append("let _g = Garde(&raw const z);")
        larg = {"q": ["u64", "i64"], "d": ["u32", "i32"] * 2, "m": ["u16", "i16"] * 4, "o": ["u8", "i8"] * 8}; tout = [(f"z.{c}.{k}", t) for c, ts in larg.items() for k, t in enumerate(ts)] + ([("z.l", "u128")] * 3 if o.large else [])
        s.cases = [c for c in tout if c[0][2] in r.choice(["qd", "dm", "mo", "qdmo", "ql", "q"])] or tout; r.shuffle(s.cases); s.cases = s.cases[:r.randint(1, 6)]; s.atom = [("", "u64", "(&raw mut z.q.0)"), ("", "u32", "(&raw mut z.d.2)"), ("", "u16", "(&raw mut z.m.2)"), ("", "u8", "(&raw mut z.o.8)")]
        for k in range(r.randint(0, 3)): t = r.choice(ENT); L.append(f"let mut c{k}: {t} = {s.src(t)}; let p_{k} = &raw mut c{k};"); s.cases += [(f"c{k}", t), (f"(*p_{k})", t)]; s.v.append((f"c{k}", t, f"p_{k}"))
        for k in range(r.choice([0, 2, 5, 12])): t = r.choice(ENT); L.append(f"let v{k + 900}: {t} = {s.e(t, 3)};"); s.v.append((f"v{k + 900}", t, None))  # vivantes jusqu'au bout
        L.append("let mut h = 0u64;")
        for _ in range(r.randint(1, 7)):
            if r.random() < .6: x, t = r.choice(s.cases); L.append(f"{x} = {s.simple(t)};")
            if s.froid and r.random() < .3: L.append(f"if {s.simple('u64')} {r.choice(['<', '>=', '!='])} {s.simple('u64')} {{ gele(3); }}")
            t = r.choice(ENT); L.append(f"h = wrapping_add(rotate_left(h, 7) ^ ({s.usage(t)} as u64), 0x9E37);")
            if r.random() < .2: s.n += 1; n = s.n; x, u, a = r.choice(s.atom); L.append(f"let a_{n} = atomic_{r.choice(['xor', 'and', 'or', 'xadd'])}::<{u}, {u}, {{ AtomicOrdering::SeqCst }}>({a}, {s.simple(u)}); " + (f"if {s.simple('u64')} < {s.simple('u64')} {{ gele(4); }}" if r.random() < .6 else "")); s.v.append((f"a_{n}", u, None))
        L += [f"h = wrapping_add(rotate_left(h, 7) ^ ({x} as u64), 0x9E37);" for x in [v[0] for v in s.v] + ["z.q.0", "z.q.1"]]
        p = ", ".join([f"{n}: {t}" for n, t in s.par] + [f"{n}: &{t}" for n, t in s.ref] + [f"{n}: &[{t}; 8]" for n, t in s.tab])
        arg = ", ".join([f"{t}::tire(r)" for _, t in s.par] + [f"&{t}::tire(r)" for _, t in s.ref] + [f"&std::array::from_fn(|_| {t}::tire(r))" for _, t in s.tab]); corps = "\n".join(L)
        return f"#[inline(never)] fn g{s.i}({p}) -> u64 {{ unsafe {{\n{corps}\nh }} }}", f"    passe(\"g{s.i}\", |r| g{s.i}({arg}));"
def nonsigne(t): return "u" + t[1:] if t != "isize" else "usize"
def programme(g):
    r = random.Random(g); fs = [(P if r.random() < o.p else F)(r, i).texte() for i in range(o.f)]
    T = "\n".join(f"impl Tire for {t} {{ fn tire(r: &mut R) -> Self {{ const B: [{t}; 14] = [0, 1, 2, 3, 7, 8, {t}::MAX, {t}::MIN, {t}::MAX - 1, {t}::MIN + 1, {t}::MAX / 2, {t}::MAX / 2 + 1, {t}::MAX / 3, 16]; let x = r.suivant(); if x & 3 != 0 {{ B[(x >> 8) as usize % 14] }} else if x & 4 != 0 {{ (1 as {t}).wrapping_shl((x >> 8) as u32) }} else {{ (x ^ r.suivant().rotate_left(31)) as {t}{' ^ (r.suivant() as ' + t + ') << 64' if '128' in t else ''} }} }} }} #[inline(never)] fn id_{t}(x: {t}) -> {t} {{ std::hint::black_box(x) }} #[inline(never)] fn boum_{t}(x: {t}, c: bool) -> {t} {{ if c {{ panic!() }} std::hint::black_box(x) }}" for t in ENT) + "\n#[cold] #[inline(never)] fn gele(x: u64) { std::hint::black_box([x; 20]); }"
    return "#![feature(core_intrinsics, adt_const_params)] #![allow(warnings, internal_features)]\nuse std::intrinsics::{wrapping_add, wrapping_sub, wrapping_mul, add_with_overflow, sub_with_overflow, mul_with_overflow, unchecked_shl, unchecked_shr, rotate_left, rotate_right, ctpop, unchecked_div, unchecked_rem, atomic_xadd, atomic_xsub, atomic_xor, atomic_and, atomic_or, atomic_cxchg, AtomicOrdering};\n" \
        "#[derive(Clone, Copy)] #[repr(C)] struct Q(u64, i64); #[derive(Clone, Copy)] #[repr(C)] struct D(u32, i32, u32, i32); #[derive(Clone, Copy)] #[repr(C)] struct M(u16, i16, u16, i16, u16, i16, u16, i16); #[derive(Clone, Copy)] #[repr(C)] struct O(" + "u8, i8, " * 8 + "); #[repr(C)] union Z { l: u128, q: Q, d: D, m: M, o: O }\nstatic mut VU: u64 = 0; struct Garde(*const Z); impl Drop for Garde { #[inline(never)] fn drop(&mut self) { unsafe { VU = (VU.rotate_left(9) ^ (*self.0).q.0).wrapping_mul(31).wrapping_add((*self.0).q.1 as u64) } } }\n" \
        "pub struct R(u64); impl R { #[inline(never)] fn suivant(&mut self) -> u64 { self.0 = self.0.wrapping_mul(0x5851F42D4C957F2D).wrapping_add(0x14057B7EF767814F); self.0 ^ self.0 >> 29 } } trait Tire { fn tire(r: &mut R) -> Self; }\n" + T + \
        "\n#[inline(never)] fn passe(n: &str, f: impl Fn(&mut R) -> u64) { let mut r = R(n.len() as u64 * 77 + 5); let (mut h, mut p) = (0u64, 0); for _ in 0..400 { match std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| f(&mut r))) { Ok(x) => h = h.rotate_left(5).wrapping_mul(31).wrapping_add(x), Err(_) => { p += 1; h ^= 0x55 + p } } h ^= unsafe { VU } } println!(\"{n} {h:016x} {p}\"); }\n" \
        + "\n".join(f for f, _ in fs) + "\nfn main() { std::panic::set_hook(Box::new(|_| {}));\n" + "\n".join(c for _, c in fs) + "\n}\n"
MODES = {"llvm": {"RUSTC_DEV_BACKEND": "llvm"}, "passe": {"RUSTC_LOG": "rustc_codegen_cranelift=info"}, "cranelift": {"CG_CLIF_ENABLE_VERIFIER": "1"}}
if o.court: del MODES["cranelift"]
def un(g):
    d = f"{S}/{g}"; os.makedirs(d); open(d + "/m.rs", "w").write(programme(g)); s = {}; echappe = []
    for m, env in MODES.items():
        q = subprocess.run([f"{R}/tc/{o.tc}/bin/rustc", "--edition=2024", "-Awarnings", "-A", "arithmetic_overflow", *([] if m == "llvm" else ["-Zcodegen-backend=cranelift"]), "-C", f"linker={os.path.expanduser('~/.cargo/cc-rapide')}", "-o", f"{d}/{m}", "m.rs"], cwd=d, env={**os.environ, "RUSTC_BOOTSTRAP": "1", **env}, capture_output=True, text=True, errors="replace")
        # Les fonctions intrinsèques envoient la crate à LLVM si on ne force pas le moteur : l'essai ne comparerait que LLVM à lui-même.
        if not q.returncode and ("cranelift" in subprocess.run(["readelf", "-p", ".comment", f"{d}/{m}"], capture_output=True, text=True).stdout.lower()) != (m != "llvm"): return g, f"{m} : pas le moteur attendu", echappe
        if q.returncode: return g, f"{m} : rustc {q.returncode}\n" + "\n".join(l for l in q.stderr.splitlines() if " INFO " not in l)[-1500:], echappe
        if m == "passe": echappe = [l.split("goes to Cranelift: ")[1] for l in q.stderr.splitlines() if "goes to Cranelift" in l and re.search(r"\d+g\d+ goes", l)]
        try: q = subprocess.run([f"{d}/{m}"], capture_output=True, text=True, timeout=120, errors="replace")
        except subprocess.TimeoutExpired: return g, f"{m} : ne finit pas", echappe
        s[m] = q.stdout.splitlines() if q.returncode == 0 else q.stdout.splitlines() + [f"code {q.returncode} {q.stderr[-300:]}"]
    e = [f"{x}  |  {m} : {y}" for m in MODES if m != "llvm" for x, y in zip(s["llvm"], s[m] + ["rien"] * len(s["llvm"])) if x != y]
    if not e and not o.garde: shutil.rmtree(d)
    return g, "\n".join(e), echappe
n = 0; E = []
with cf.ThreadPoolExecutor(o.j) as x:
    for g, e, ech in x.map(un, range(o.g, o.g + o.n)):
        E += ech
        if e: n += 1; print(f"graine {g} ({S}/{g}) :\n{e[:1200]}", flush=True)
c = {k: E.count(k) for k in sorted(set(E))}; print(f"{o.tc} : {o.n} programmes, {o.n * o.f} fonctions × 400 appels, {n} en échec ; {len(E)} fonctions laissées à Cranelift {c or ''}"); shutil.rmtree(S) if not n and not o.garde else None; sys.exit(bool(n))
