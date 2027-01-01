#!/usr/bin/env python3
"""g-colonne.py <chaîne> : une fonction décalée sur sa ligne, d'un build à l'autre, de 1, 256, 65 536 ou -66 048 colonnes, avec le cache et le graphe en -O (et en debug avec -Cincremental). La position de panique, la pile et, en -O, le programme
entier doivent être ceux d'un build neuf."""
import hashlib, os, re, shutil, subprocess, sys
P = os.environ["PARTAGE"]; R = f"{P}/tc/{sys.argv[1]}/bin/rustc"; S = f"{P}/target/colonne"; shutil.rmtree(S, ignore_errors=True); os.makedirs(S + "/o"); C = S + "/c"; mal = n = repris = 0
def source(p, sorte):
    f = "fn f(v: &[u32], i: usize) -> u32 { v[i] }"; d = "/*" + "x" * p + "*/ "
    l = {"fonction": d + "#[inline(never)] " + f, "intégrée": d + "#[inline(always)] " + f, "dans le corps": "#[inline(never)] fn f(v: &[u32], i: usize) -> u32 { " + d + "v[i] }", "macro": "macro_rules! m { ($n:ident) => { #[inline(never)] " + f.replace("fn f", "fn $n") + " } } " + d + "m!(f);", "méthode": "struct S; impl S { " + d + "#[inline(never)] " + f + " } " + "fn f(v: &[u32], i: usize) -> u32 { S::f(v, i) }", "fermeture": "fn f(v: &[u32], i: usize) -> u32 { " + d + "let c = |j: usize| v[j]; std::hint::black_box(c)(i) }"}[sorte]
    open(S + "/e.rs", "w").write("fn a() -> u32 { 1 }\n" + l + "\n" + "".join(f"mod m{i} {{ #[inline(never)] pub fn g(x: u32) -> u32 {{ x.checked_mul({i}).unwrap() }} }}\n" for i in range(1, 6)) + "fn main() { let v = vec![1u32]; println!(\"{}\", a() + " + " + ".join(f"m{i}::g(2)" for i in range(1, 6)) + " + f(&v, std::env::args().count() + 5)); }\n")
def go(mode, dbg):
    env = {a: b for a, b in os.environ.items() if not a.startswith(("CARGO", "RUST"))}; env["XDG_CACHE_HOME"] = S + "/xdg"; a = ["-Cincremental=" + C] if mode == "debug" else ["-Copt-level=3", "-Cembed-bitcode=no", "-Ccodegen-units=16"]; open(S + "/j", "w").close()
    if mode != "debug": env.update(RUSTC_MODULE_CACHE=C, RUSTC_RELEASE_GRAPH="1", RUSTC_MODULE_CACHE_LOG=S + "/j")
    r = subprocess.run([R, "--crate-name", "e", "--edition=2024", "e.rs", "--emit=dep-info,metadata,link", "-Cmetadata=abc", f"-Cdebuginfo={dbg}", "--out-dir", S + "/o", *a], cwd=S, env=env, capture_output=True, text=True)
    if r.returncode: sys.exit(r.stderr)
    x = subprocess.run([S + "/o/e"], cwd=S, env={**os.environ, "RUST_BACKTRACE": "1"}, capture_output=True, text=True); return re.sub(r"\(\d+\)|0x[0-9a-f]+", "", x.stderr), hashlib.md5(open(S + "/o/e", "rb").read()).hexdigest() if mode != "debug" else "", sum(l.startswith("graph\tfound") for l in open(S + "/j"))
for mode in ("release", "debug"):
    for dbg in (0, 1, 2):
        for sorte in ("fonction", "intégrée", "dans le corps", "macro", "méthode", "fermeture"):
            shutil.rmtree(C, ignore_errors=True); source(10, sorte); go(mode, dbg); suite = []
            # +256, +256, +1, +65 536, -66 048, +256
            for p in (266, 522, 523, 523 + 65536, 11, 267): source(p, sorte); r = go(mode, dbg); suite.append((p, r)); repris += r[2]
            for p, r in suite:
                shutil.rmtree(C, ignore_errors=True); source(p, sorte); v = go(mode, dbg); n += 1
                if r[:2] != v[:2] or "e.rs:2:" not in v[0]: mal += 1; print(f"ÉCART {mode}, debug {dbg}, {sorte}, {p} : {re.findall(r'e.rs:2:[0-9]+', r[0])[:3]} au lieu de {re.findall(r'e.rs:2:[0-9]+', v[0])[:3]}{'' if r[0] != v[0] else ' (programme)'}", flush=True)
print(f"{n} cas, {repris} unités reprises par le graphe, {mal} écarts"); mal or shutil.rmtree(S); sys.exit(bool(mal))
