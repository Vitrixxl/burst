#!/usr/bin/env python3
"""generation.py <chaîne> [témoin] : la génération et la collecte par plusieurs fils. Mêmes objets et mêmes messages qu'avec un seul, à froid et après une modification ;
les erreurs qui ne viennent qu'à la collecte ou à la génération sortent une fois, dans le même ordre, comme celles du témoin (une chaîne d'avant ou 1.100.1) ; aucun objet ne reste après une erreur."""
import glob, hashlib, os, re, shutil, subprocess, sys, tempfile
R = os.path.expanduser("~/.cache/rustc-rapide"); c = sys.argv[1]; tem = sys.argv[2] if len(sys.argv) > 2 else "1.100.1"; d = tempfile.mkdtemp(prefix="gen-"); rates = n = 0; FILS = ("1", "2", "6", "12")
def rustc(t, src, dos, fils, *plus, inc=True):
    f = f"{d}/{dos}"; os.makedirs(f + "/o", exist_ok=True); open(f + "/x.rs", "w").write(src); e = {k: v for k, v in os.environ.items() if not k.startswith(("CARGO", "RUST"))} | {"RUSTC_JOBS_FRONTEND": fils, "RUST_BACKTRACE": "0"}
    r = subprocess.run([f"{R}/tc/{t}/bin/rustc", "--crate-name", "x", "--edition", "2024", "x.rs", "--crate-type", "lib", "--emit=dep-info,metadata,link", "-Cembed-bitcode=no", "-Cdebuginfo=1", "--out-dir", "o", "--json=diagnostic-rendered-ansi,artifacts", "--error-format=json", *(["-Cincremental=inc"] if inc else []), *plus], cwd=f, env=e, capture_output=True, text=True, timeout=300)
    import json; M = []
    for l in r.stderr.splitlines():
        try: j = json.loads(l)
        except ValueError: M.append("BRUT " + re.sub(r"\(\d+\)", "()", l)); continue
        if "rendered" in j: M.append(re.sub(r"long-type-\d+", "long-type", re.sub(r"/[^ ]*?/lib/rustlib/src/rust/", "/RUST/", re.sub(r"\x1b\[[0-9;]*m", "", j["rendered"]))))
    return r.returncode, M, f
def objets(f):
    w = f + "/m"; shutil.rmtree(w, True); os.makedirs(w); subprocess.run(["ar", "x", f + "/o/libx.rlib"], cwd=w, check=True); return sorted((re.sub(r"\.[^.]+(?=\.rcgu)", "", x), hashlib.md5(open(f"{w}/{x}", "rb").read()).hexdigest()) for x in os.listdir(w) if x != "lib.rmeta-link")
def veut(nom, bon, detail=""):
    global rates, n
    n += 1; rates += not bon; print(("ok    " if bon else "RATÉ  ") + nom + ("" if bon else "\n" + str(detail)[:1500]), flush=True)
def module(i, v=0): return f"pub mod m{i} {{ use std::collections::BTreeMap; #[derive(Clone, Debug, PartialEq, Default)] pub struct S{i} {{ pub a: Vec<u{[8, 16, 32, 64][i % 4]}>, pub b: Option<String> }} pub static T{i}: [&str; 2] = [\"t{i}\", \"{v}\"]; pub fn f(x: &[S{i}]) -> String {{ let mut m: BTreeMap<String, Vec<S{i}>> = BTreeMap::new(); for s in x {{ m.entry(format!(\"{{:?}}-{{}}-{v}\", s, T{i}[0])).or_default().push(s.clone()); }} let r: Result<u32, std::num::ParseIntError> = T{i}[1].parse(); format!(\"{{m:?}} {{r:?}}\") }} pub async fn g(x: u32) -> u32 {{ x + {i} }} pub const fn k(n: u32) -> u32 {{ if n < 2 {{ 1 }} else {{ k(n - 1) + k(n - 2) }} }} pub const K: u32 = k({i} % 11); pub fn h() -> Box<dyn Fn(u32) -> u32> {{ Box::new(move |x| x + K) }} }}\n"
try:
    gros = "".join(module(i) for i in range(160)); change = gros.replace(module(7), module(7, 1)).replace(module(90), module(90, 2)); H = {}
    for inc in (True, False):
        for f in FILS:
            k = f"{'inc' if inc else 'sans'}-{f}"; r, M, w = rustc(c, gros, "o", f, inc=inc); H[k] = (r, M, objets(w) if r == 0 else None)
            if inc: r, M, w = rustc(c, change, "o", f); H["m" + k] = (r, M, objets(w) if r == 0 else None); veut(f"aucun objet ne reste, {f} fils", not glob.glob(w + "/o/*.rcgu*"), glob.glob(w + "/o/*.rcgu*")[:3])
            shutil.rmtree(d + "/o")
    for p, t in (("inc-", "à froid, incrémental"), ("minc-", "après une modification"), ("sans-", "à froid, sans incrémental")):
        for f in FILS[1:]: veut(f"mêmes objets, {t}, 1 fil contre {f} ({len(H[p + '1'][2])} objets)", H[p + "1"][0] == 0 and H[p + f] == H[p + "1"], (H[p + f][:2], [a[0] for a, b in zip(H[p + f][2] or [], H[p + "1"][2]) if a != b][:4]))
    # erreurs tardives : au milieu de beaucoup de code sain, et plusieurs à la fois
    corps = lambda *x: "".join(module(i) for i in range(40)) + "\n".join(x) + "".join(module(i) for i in range(40, 80))
    E = {"constante fausse à la collecte": corps("pub fn petit<T>() -> usize { const { assert!(size_of::<T>() < 8, \"trop grand\") }; 1 }", "pub mod e1 { pub fn a() -> usize { super::petit::<[u8; 9]>() } }", "pub mod e2 { pub fn a() -> usize { super::petit::<[u8; 10]>() } }"),
         "récursion sans fin": corps("pub fn rec<T>(n: u32, x: &T) -> u32 { if n == 0 { 0 } else { rec(n - 1, &(x, x)) } }", "pub mod r { pub fn a() -> u32 { super::rec(3, &1u8) } }"),
         "type trop grand": corps("pub mod t { pub struct G([u64; 1 << 60]); pub fn a(x: &G) -> u64 { x.0[3] } pub fn b() -> u64 { let x = [[1u64; 1 << 40]; 1 << 40]; x[0][1] } }"),
         "indice et débordement dans des constantes": corps("pub mod o { pub trait V { const V: u8; } impl V for u8 { const V: u8 = 255; } pub struct P<T>(T); impl<T: V> P<T> { pub const S: u8 = T::V + 1; } pub fn a() -> u8 { P::<u8>::S } }"),
         "erreur de types, et une erreur tardive cachée derrière": corps("pub fn petit<T>() -> usize { const { assert!(size_of::<T>() < 8) }; 1 }", "pub mod e1 { pub fn a() -> usize { super::petit::<[u8; 9]>() } }", "pub mod f { pub fn a() -> u32 { \"x\" } pub fn b() -> String { 3 } }"),
         "erreur d'emprunt, et une erreur tardive cachée derrière": corps("pub fn petit<T>() -> usize { const { assert!(size_of::<T>() < 8) }; 1 }", "pub mod e1 { pub fn a() -> usize { super::petit::<[u8; 9]>() } }", "pub mod f { pub fn a() -> usize { let v = vec![1]; let w = v; v.len() + w.len() } }"),
         "avertissements seulement": corps("pub mod w { pub fn a() { let x = 1; } fn jamais() {} pub fn b(x: &[u8]) -> u8 { let v = [1u8, 2]; v[0] / 1 } }"),
         "pile de plus de 2 Go": corps("pub mod p1 { pub fn a() -> u8 { let x = [1u8; 3 << 30]; std::hint::black_box(&x)[7] } }", "pub mod p2 { pub fn a() -> u8 { let x = [2u8; 3 << 30]; std::hint::black_box(&x)[9] } }")}
    for nom, src in E.items():
        for inc in (False, True):
            V = []
            for t, f in [(tem, "1")] + [(c, f) for f in ("1", "6", "12", "6")]: r, M, w = rustc(t, src, "e", f, inc=inc); V.append((r, [m for m in M])); reste = glob.glob(w + "/o/*.rcgu*"); shutil.rmtree(d + "/e"); (t == c and r and reste) and veut(f"{nom} : aucun objet ne reste", False, reste[:3])
            i = " (incrémental)" if inc else ""; A = V[1]; veut(f"{nom}{i} : mêmes messages à 1, 6 et 12 fils ({len(A[1])}, code {A[0]})", all(v == A for v in V[2:]), [v for v in V[2:] if v != A][:1] + [A])
            if nom != "pile de plus de 2 Go": veut(f"{nom}{i} : comme {tem}", V[0] == A, [V[0], A])
finally: shutil.rmtree(d, True)
print(f"{c} : {rates} raté(s) sur {n}"); sys.exit(rates > 0)
