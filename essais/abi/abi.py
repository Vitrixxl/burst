#!/usr/bin/env python3
"""abi.py <chaîne> [-n programmes] [-f fonctions] [-j N] [-g graine] : des fonctions C tirées au hasard, appelées depuis Rust et l'inverse.
Entiers, flottants, __int128, structures imbriquées, alignées ou compactées, par valeur et en retour : chaque champ doit arriver intact des deux côtés."""
import argparse, concurrent.futures as cf, os, random, subprocess, tempfile, shutil, sys
R = os.path.expanduser("~/.cache/rustc-rapide"); a = argparse.ArgumentParser(); a.add_argument("tc"); a.add_argument("-n", type=int, default=60); a.add_argument("-f", type=int, default=40); a.add_argument("-j", type=int, default=12); a.add_argument("-g", type=int, default=1); a.add_argument("--llvm", action="store_true"); o = a.parse_args()
S = tempfile.mkdtemp(prefix="abi-")
BASE = [("u8", "uint8_t"), ("i8", "int8_t"), ("u16", "uint16_t"), ("i16", "int16_t"), ("u32", "uint32_t"), ("i32", "int32_t"), ("u64", "uint64_t"), ("i64", "int64_t"), ("f32", "float"), ("f64", "double"), ("i128", "__int128"), ("*const u8", "const uint8_t*")]
class G:
    def __init__(s, g): s.r = random.Random(g); s.st = []
    def base(s): return s.r.choice(BASE[:10] * 3 + BASE[10:])
    def struct(s, prof=0):
        n = len(s.st); champs = []
        for i in range(s.r.choice([1, 1, 2, 2, 3, 4, 6])):
            champs.append(s.r.choice(s.st) if s.st and prof < 2 and s.r.random() < .2 else ("b", *s.base()))
        att = s.r.choice([None] * 5 + ["align16"] * 3 + ["align8", "packed"])
        if att == "packed" and any(c[0] != "b" for c in champs): att = None
        x = ("s", n, champs, att); s.st.append(x); return x
    def ty(s): return s.r.choice(s.st) if s.st and s.r.random() < .45 else ("b", *s.base())
    def val(s, t):
        if t[0] == "s": return [s.val(c) for c in t[2]]
        k = t[1]
        if k[0] == "f": return s.r.randint(-1000, 1000) + .5
        if k[0] == "*": return s.r.randint(1, 1 << 40)
        b = int(k[1:]); v = s.r.getrandbits(b); return v - (1 << b) if k[0] == "i" and v >> (b - 1) else v
rust = lambda t: f"S{t[1]}" if t[0] == "s" else t[1]
c = lambda t: f"struct S{t[1]}" if t[0] == "s" else t[2]
def vr(t, v):
    if t[0] == "s": return f"S{t[1]} {{ " + ", ".join(f"f{i}: {vr(x, y)}" for i, (x, y) in enumerate(zip(t[2], v))) + " }"
    return f"{v}usize as *const u8" if t[1][0] == "*" else f"{v}{t[1]}" if v >= 0 else f"({v}{t[1]})"
def vc(t, v):
    if t[0] == "s": return f"(struct S{t[1]}){{ " + ", ".join(f".f{i} = {vc(x, y)}" for i, (x, y) in enumerate(zip(t[2], v))) + " }"
    if t[1][0] == "*": return f"(const uint8_t*){v}ull"
    if t[1][0] == "f": return f"({t[2]}){v}"
    if t[1] == "i128": u = v & ((1 << 128) - 1); return f"(__int128)(((unsigned __int128){u >> 64}ull << 64) | {u & ((1 << 64) - 1)}ull)"
    return f"({t[2]}){v & ((1 << 64) - 1)}ull"
def egal(t, v, e, lang):
    if t[0] == "s":
        r = []
        for i, (x, y) in enumerate(zip(t[2], v)): r += egal(x, y, f"{e}.f{i}", lang)
        return r
    return [f"{e} == {vr(t, v)}"] if lang == "r" else [f"{e} == {vc(t, v)}"]
def programme(g):
    s = G(g); [s.struct() for _ in range(s.r.randint(3, 9))]
    C = ["#include <stdint.h>", "#include <stdio.h>"]; U = ["#![allow(warnings)]"]
    for t in s.st:
        al = {"align16": ("__attribute__((aligned(16)))", "C, align(16)"), "align8": ("__attribute__((aligned(8)))", "C, align(8)"), "packed": ("__attribute__((packed))", "C, packed"), None: ("", "C")}[t[3]]
        C.append(f"struct {al[0]} S{t[1]} {{ " + " ".join(f"{c(x)} f{i};" for i, x in enumerate(t[2])) + " };"); U.append(f"#[repr({al[1]})] #[derive(Clone, Copy)] struct S{t[1]} {{ " + ", ".join(f"f{i}: {rust(x)}" for i, x in enumerate(t[2])) + " }")
    main = []; ext = []; appels = []
    for k in range(o.f):
        A = [s.ty() for _ in range(s.r.choice([0, 1, 2, 3, 5, 7, 9, 12]))]; ret = s.ty() if s.r.random() < .8 else None; V = [s.val(t) for t in A]; rv = s.val(ret) if ret else None
        rr = f" -> {rust(ret)}" if ret else ""; cr = c(ret) if ret else "void"
        ext.append(f"fn c{k}({', '.join(f'a{i}: {rust(t)}' for i, t in enumerate(A))}){rr};")
        ec = [x for i, (t, v) in enumerate(zip(A, V)) for x in egal(t, v, f"a{i}", "c")]; er = [x for i, (t, v) in enumerate(zip(A, V)) for x in egal(t, v, f"a{i}", "r")]
        C.append(f"extern int fautes; {cr} c{k}({', '.join(f'{c(t)} a{i}' for i, t in enumerate(A)) or 'void'}) {{ " + " ".join(f'if (!({e})) {{ fautes++; printf("C c{k} : %s\\n", "{e.split(" ==")[0]}"); }}' for e in ec) + (f" return {vc(ret, rv)};" if ret else "") + " }")
        C.append(f"extern {cr} r{k}({', '.join(c(t) for t in A) or 'void'});")
        U.append(f"#[unsafe(no_mangle)] pub extern \"C\" fn r{k}({', '.join(f'a{i}: {rust(t)}' for i, t in enumerate(A))}){rr} {{ unsafe {{ " + " ".join(f'if !({{ {e.split(" ==")[0]} }} == {e.split("== ", 1)[1]}) {{ fautes += 1; println!("Rust r{k} : {e.split(" ==")[0]}"); }}' for e in er) + (f" {vr(ret, rv)}" if ret else "") + " } }")
        res = [f'if !({{ {e.split(" ==")[0]} }} == {e.split("== ", 1)[1]}) {{ fautes += 1; println!("retour de c{k} : {e.split(" ==")[0]}"); }}' for e in egal(ret, rv, "r", "r")] if ret else []
        main.append("{ " + ("let r = " if ret else "") + f"c{k}({', '.join(vr(t, v) for t, v in zip(A, V))}); " + " ".join(res) + " }")
        resc = [f'if (!({e})) {{ fautes++; printf("retour de r{k} : %s\\n", "{e.split(" ==")[0]}"); }}' for e in egal(ret, rv, "r", "c")] if ret else []
        appels.append("{ " + (f"{cr} r = " if ret else "") + f"r{k}({', '.join(vc(t, v) for t, v in zip(A, V))}); " + " ".join(resc) + " }")
    mode = g % 5  # variadiques : 0, que des entiers (Cranelift) ; 1, tout (la crate entière part chez LLVM) ; sinon aucune
    for k in range(o.f // 4 if mode < 2 else 0):
        var = [t for t in BASE if t[0] in ("i32", "u32", "u64", "i64", "*const u8") + (("f64", "i128") if mode else ())]; fixe = [s.ty() for _ in range(s.r.choice([0, 1, 2, 4]))]; A = [("b", *s.r.choice(var)) if s.r.random() < .75 or not s.st or not mode else s.r.choice(s.st) for _ in range(s.r.choice([0, 1, 3, 5, 8, 12]))]; V = [s.val(t) for t in A]; W = [s.val(t) for t in fixe]; ret = ("b", *s.r.choice(BASE)); rv = s.val(ret)
        ext.append(f"fn w{k}({', '.join(['n: i32'] + [f'a{i}: {rust(t)}' for i, t in enumerate(fixe)] + ['...'])}) -> {rust(ret)};")
        f = lambda e: f'if (!({e})) {{ fautes++; printf("C w{k} : %s\\n", "{e.split(" ==")[0]}"); }}'
        C.append(f"{c(ret)} w{k}({', '.join(['int n'] + [f'{c(t)} a{i}' for i, t in enumerate(fixe)] + ['...'])}) {{ __builtin_va_list l; __builtin_va_start(l, {f'a{len(fixe) - 1}' if fixe else 'n'}); " + " ".join(f(x) for i, (t, v) in enumerate(zip(fixe, W)) for x in egal(t, v, f"a{i}", "c")) + " ".join(f"{{ {c(t)} v{i} = __builtin_va_arg(l, {c(t)}); " + " ".join(f(x) for x in egal(t, v, f"v{i}", "c")) + " }" for i, (t, v) in enumerate(zip(A, V))) + f" __builtin_va_end(l); return {vc(ret, rv)}; }}")
        main.append(f'{{ let r = w{k}({", ".join(["7i32"] + [vr(t, v) for t, v in zip(fixe + A, W + V)])}); if r != {vr(ret, rv)} {{ fautes += 1; println!("retour de w{k}"); }} }}')
    C.append("void appelle_rust(void) { " + "\n".join(appels) + " fflush(stdout); }")
    U.append("#[unsafe(no_mangle)] pub static mut fautes: i32 = 0;\n#[link(name = \"c_essai\", kind = \"static\")] unsafe extern \"C\" { fn appelle_rust(); " + "\n".join(ext) + " }\nfn main() { unsafe { " + "\n".join(main) + "\nappelle_rust(); std::process::exit(if fautes == 0 { 0 } else { 1 }) } }")
    return "\n".join(C), "\n".join(U)
def un(g):
    d = f"{S}/{g}"; os.makedirs(d); C, U = programme(g); open(d + "/c.c", "w").write(C); open(d + "/m.rs", "w").write(U); e = {**os.environ, "RUSTC_BOOTSTRAP": "1"}
    if o.llvm: e["RUSTC_DEV_BACKEND"] = "llvm"
    for x in (["cc", "-O1", "-w", "-c", "c.c", "-o", "c.o"], ["ar", "rcs", "libc_essai.a", "c.o"], [f"{R}/tc/{o.tc}/bin/rustc", "--edition=2024", "-g", "-L", ".", "m.rs"]):
        q = subprocess.run(x, cwd=d, env=e, capture_output=True, text=True)
        if q.returncode: return g, "construction : " + (q.stderr[:300] if "error" in q.stderr else q.stderr[-300:])
    clif = "cranelift" in subprocess.run(["readelf", "-p", ".comment", d + "/m"], capture_output=True, text=True).stdout.lower()
    q = subprocess.run([d + "/m"], capture_output=True, text=True, timeout=30); shutil.rmtree(d) if q.returncode == 0 else None
    CLIF.append(clif)
    return g, "" if q.returncode == 0 else f"code {q.returncode} : " + " | ".join(q.stdout.splitlines()[:4])
n = 0; CLIF = []
with cf.ThreadPoolExecutor(o.j) as x:
    for g, r in x.map(un, range(o.g, o.g + o.n)):
        if r: n += 1; print(f"  graine {g} : {r}") if n <= 12 else None
print(f"{o.tc}{' (LLVM)' if o.llvm else ''} : {o.n} programmes, {o.n * o.f * 2} fonctions, {sum(CLIF)} programmes par Cranelift, {n} en échec", "" if not n else S); shutil.rmtree(S) if not n else None; sys.exit(bool(n))
