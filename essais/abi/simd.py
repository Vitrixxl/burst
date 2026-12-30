#!/usr/bin/env python3
"""simd.py <chaîne> [-j N] [-g graine] : chaque fonction de std::arch que ce processeur sait exécuter, appelée sur des valeurs au hasard par LLVM et par Cranelift ; les octets du résultat doivent être les mêmes."""
import argparse, concurrent.futures as cf, glob, os, random, re, subprocess, tempfile, shutil, sys
R = os.path.expanduser("~/.cache/rustc-rapide"); a = argparse.ArgumentParser(); a.add_argument("tc"); a.add_argument("-j", type=int, default=12); a.add_argument("-g", type=int, default=1); a.add_argument("--essais", type=int, default=6); a.add_argument("--paquet", type=int, default=15); a.add_argument("-v", action="store_true"); o = a.parse_args()
S = tempfile.mkdtemp(prefix="simd-"); src = f"{R}/src/patch-uni/library/stdarch/crates/core_arch/src"
CPU = {{"sse4_1": "sse4.1", "sse4_2": "sse4.2", "pni": "sse3", "abm": "lzcnt", "sha_ni": "sha", "cx16": "cmpxchg16b", "pclmulqdq": "pclmulqdq"}.get(x, x) for x in re.search(r"flags\s*:(.*)", open("/proc/cpuinfo").read())[1].split()}
NON = re.compile(r"rdtsc|rdrand|rdseed|cpuid|xsave|xrstor|fxsave|fxrstor|csr|clflush|mwait|monitor|pause|_bittest|_mm_setr_epi64x|getbv|setbv|fence|stream|rdpmc|undefined|_mm_prefetch|maskmoveu|_ud|tzmsk|xabort|xbegin|xend|xtest|rcp|rsqrt|set_rounding|exception|flush_zero|cmpxchg16b|_tile|_wrpkru|_rdpkru|enqcmd|movdir|kl|encodekey|_u?div(rem)?(64|128)|div64|div128|base_u|__writeeflags|_int3|_hlt")
sig = re.compile(r"\n([ \t]*)pub (?:const )?(unsafe )?(?:const )?fn (_\w+)\s*(<[^>]*>)?\s*\(([^)]*)\)\s*(?:->\s*([^{]+?))?\s*\{(.*?)\n\1\}", re.S)
def fonctions(t):
    for m in sig.finditer(t):
        avant = t[:m.start()]; yield (avant[avant.rfind("\n\n") + 1:], *m.groups()[1:])
T = {"__m128i": 16, "__m128": 16, "__m128d": 16, "__m256i": 32, "__m256": 32, "__m256d": 32, "i8": 1, "u8": 1, "i16": 2, "u16": 2, "i32": 4, "u32": 4, "i64": 8, "u64": 8, "f32": 4, "f64": 8, "__m128bh": 0, "__m256bh": 0}
fns = []; vus = set(); sautes = 0
for f in sorted(glob.glob(src + "/x86/*.rs") + glob.glob(src + "/x86_64/*.rs")):
    for at, uns, nom, gen, args, ret, corps in fonctions(open(f).read()):
        fe = [y for x in re.findall(r'target_feature\(enable = "([^"]*)"\)', at) for y in x.split(",")]
        if nom in vus or NON.search(nom) or "deprecated" in at or "#[unstable" in at or any(x not in CPU for x in fe) or any(x.startswith("avx512") for x in fe): sautes += 1; continue
        A = [x.split(":", 1)[1].strip() for x in args.split(",") if ":" in x]; ret = (ret or "").strip()
        ok = all(T.get(x) or re.fullmatch(r"\*(const|mut) (\w+)", x) or re.fullmatch(r"&(mut )?(\w+)", x) for x in A) and (not ret or T.get(ret) or ret == "(u8)")
        G = re.findall(r"const (\w+): (\w+)", gen or "")
        if not ok or "<" in ret or any(t not in ("i32", "u32") for _, t in G): sautes += 1; continue
        b = {n: int((re.search(rf"static_assert_[su]imm_bits!\({n}, (\d+)\)", corps) or [0, 0])[1]) or None for n, _ in G}; ech = "SCALE" in b; fns.append((nom, fe, G, b, A, ret, corps)); vus.add(nom)
NAN = float('nan'); INF = float('inf'); rp = lambda v, t: f'{t}::NAN.abs()' if v != v else f'{t}::INFINITY' if v == INF else f'{v!r}{t}'
def valeur(r, t):
    n = T[t]
    if t in ("__m128", "__m256", "f32"): x = [r.choice([r.randint(-1000, 1000) / 4, r.uniform(-1e6, 1e6), 0.5, -1.5, 2.5, 0.0, 3e9, 1e-20, 65535.5, NAN, -0.0, INF]) for _ in range(n // 4)]; return f"T::<_, {t}>([{', '.join(f'{rp(v, "f32")}' for v in x)}])" if n > 4 else f"({rp(x[0], "f32")})"
    if t in ("__m128d", "__m256d", "f64"): x = [r.choice([r.randint(-1000, 1000) / 4, r.uniform(-1e12, 1e12), 0.5, -2.5, 0.0, 3e9, 1e19, NAN, -0.0, INF]) for _ in range(n // 8)]; return f"T::<_, {t}>([{', '.join(f'{rp(v, "f64")}' for v in x)}])" if n > 8 else f"({rp(x[0], "f64")})"
    k = r.random(); o_ = [r.choice([0, 255, 128, 127, 1]) if k < .3 else r.choice([0, 255]) if k < .4 else r.randrange(16) if k < .5 else r.getrandbits(8) for _ in range(n)]; return f"T::<[u8; {n}], {t}>({o_})"
def appel(r, i, f):
    nom, fe, G, b, A, ret, corps = f; g = ""
    if G:
        v = []
        for n, t in G:
            if n == "SCALE": v.append(r.choice([1, 2, 4, 8]))
            elif n == "ROUNDING": v.append(r.choice([8, 9, 10, 11, 4, 0]))
            else: v.append(r.randrange(1 << (b[n] or (8 if "imm8" in n.lower() else 1))))
        g = "::<" + ", ".join(map(str, v)) + ">"
    pre = []; ar = []; index = "gather" in nom
    for j, t in enumerate(A):
        m = re.fullmatch(r"(?:\*(?:const|mut) |&(?:mut )?)(\w+)", t)
        if m: pre.append(f"let mut p{j} = P([{', '.join(str(r.getrandbits(8)) for _ in range(64))}]);"); ar.append((f"p{j}.0.as_mut_ptr().add({32 if index else 0}) as *mut _ as {t}" if t[0] == "*" else f"&mut *(p{j}.0.as_mut_ptr() as *mut {m[1]})"))
        elif index and t in ("__m128i", "__m256i"): w = 8 if "i64gather" in nom else 4; ar.append(f"T::<[i{w * 8}; {T[t] // w}], {t}>([{', '.join('0' for _ in range(T[t] // w))}])")
        else: ar.append(valeur(r, t))
    apres = " ".join(f'print!(" {{:x?}}", p{j}.0);' for j, t in enumerate(A) if re.match(r"\*mut|&mut", t)); return " ".join(pre) + f" let r = {nom}{g}({', '.join(bb(x) for x in ar)}); print!(\"{nom}{g} {{}}\", h(&r)); {apres} println!();"
bb = lambda x: x if x.startswith("&") else f"bb({x})"
RET = {f[0]: f[5] for f in fns}
def norme(l):
    """Rust ne garantit ni le signe ni la charge d'un NaN calculé"""
    m = re.match(r"(\w+)(?:::<.*?>)? ([0-9a-f]+)(.*)", l); t = RET.get(m[1], "") if m else ""; n = 4 if t in ("__m128", "__m256", "f32") else 8 if t in ("__m128d", "__m256d", "f64") else 0
    if not n: return l
    b = bytes.fromhex(m[2]); r = [b[i:i + n] for i in range(0, len(b), n)]; k = (0x7f800000, 0x7fffffff) if n == 4 else (0x7ff << 52, (1 << 63) - 1); return m[1] + " ".join("nan" if int.from_bytes(x, "little") & k[1] > k[0] else x.hex() for x in r) + m[3]
def un(k):
    paquet = fns[k:k + o.paquet]; r = random.Random(o.g * 10007 + k); d = f"{S}/{k}"; os.makedirs(d); F = []
    for i, f in enumerate(paquet): fe = ",".join(f[1]); F.append((f'#[target_feature(enable = "{fe}")] ' if fe else "") + f"#[inline(never)] unsafe fn t{i}() {{ " + "\n".join("{ " + appel(r, i, f) + " }" for _ in range(o.essais)) + " }")
    open(d + "/m.rs", "w").write("""#![allow(warnings)]
use std::arch::x86_64::*; use std::hint::black_box as bb; #[repr(align(64))] struct P([u8; 64]);
#[inline(always)] unsafe fn T<A: Copy, B: Copy>(a: A) -> B { assert!(size_of::<A>() == size_of::<B>()); std::mem::transmute_copy(&a) }
fn h<X>(x: &X) -> String { unsafe { std::slice::from_raw_parts(x as *const X as *const u8, size_of::<X>()) }.iter().map(|b| format!("{b:02x}")).collect() }
""" + "\n".join(F) + "\nfn main() { unsafe { " + " ".join(f"t{i}();" for i in range(len(paquet))) + " } }"); s = []
    for b in ("llvm", ""):
        e = {**os.environ, "RUSTC_LOG": "rustc_interface::hybrid=info", **({"RUSTC_DEV_BACKEND": b} if b else {})}; q = subprocess.run([f"{R}/tc/{o.tc}/bin/rustc", "--edition=2021", "-g", "-o", f"m{b}", "m.rs"], cwd=d, env=e, capture_output=True, text=True)
        if q.returncode: i = q.stderr.find("error"); return [(paquet[0][0], "construction " + b + q.stderr[max(i, 0):max(i, 0) + 500])], 0, 0
        clif = "cranelift" in subprocess.run(["readelf", "-p", ".comment", f"{d}/m"], capture_output=True, text=True).stdout.lower() if not b else 0
        q = subprocess.run([f"{d}/m{b}"], capture_output=True, text=True, errors="replace"); s.append((q.returncode, q.stdout.splitlines()))
    x = [(p.split(" ")[0], f"\n      {p[:200]}\n      {q[:200]}") for p, q in zip(s[0][1], s[1][1]) if p != q and norme(p) != norme(q)]
    if s[0][0] or s[1][0] or len(s[0][1]) != len(s[1][1]): x.append((paquet[0][0], f"codes {s[0][0]} et {s[1][0]}, {len(s[0][1])} et {len(s[1][1])} lignes, dernière : {(s[1][1] or [''])[-1][:80]}"))
    return x, len(s[0][1]), len(paquet) if clif else 0
n = l = cl = 0; mauvais = {}
with cf.ThreadPoolExecutor(o.j) as x:
    for e, k, c in x.map(un, range(0, len(fns), o.paquet)):
        l += k; cl += c
        for nom, d in e: mauvais.setdefault(nom.split("::")[0], []).append(d)
for m, d in list(mauvais.items())[:40 if o.v else 15]: print(f"  {m} ({len(d)}) : {d[0]}")
print(f"{o.tc} : {len(fns)} fonctions de std::arch dont {cl} par Cranelift ({sautes} sautées), {l} résultats comparés, {len(mauvais)} fonctions en écart", S)
