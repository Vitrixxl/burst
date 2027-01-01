#!/usr/bin/env python3
"""g-avert.py <chaîne> : une crate qui a un avertissement, et un fichier de la session d'avant effacé, vidé ou coupé. En debug avec -Cincremental, et en -O avec le graphe. Le build suivant, avec ou sans modification, doit réussir, dire une fois les mêmes
avertissements qu'un build neuf (sans compter ceux de rustc sur le fichier lui-même, en debug), et donner le même programme. Le rustc officiel plante si query-cache.bin manque."""
import glob, hashlib, os, re, shutil, subprocess, sys
P = os.environ["PARTAGE"]; R = f"{P}/tc/{sys.argv[1]}/bin/rustc" if "/" not in sys.argv[1] else sys.argv[1]; S = f"{P}/target/avert"; shutil.rmtree(S, ignore_errors=True); os.makedirs(S); mal = n = 0
def source(k): open(S + "/w.rs", "w").write("fn inutile() {}\n" + "struct Tab<T, const N: usize>([T; N]);\ntype T16 = Tab<u8, 16>;\nstruct Deux(T16, Tab<T16, { 1 + 1 }>);\nimpl Deux { fn taille() -> usize { std::mem::size_of::<Deux>() } }\n" + "\n" * k + "#[derive(Debug)]\nstruct Point { x: u64, y: u64 }\n" + "".join(f"#[inline(never)]\nfn f{i}(x: u64) -> u64 {{ let mut v: Vec<u64> = (0..x).map(|y| y * {i + k}).collect(); v.iter().sum::<u64>() + x }}\n" for i in range(9)) + "fn main() { let p = Point { x: 1, y: 2 }; println!(\"{p:?} {} {}\", Deux::taille(), " + " + ".join(f"f{i}(4)" for i in range(9)) + "); }\n")
def go(mode, c):
    env = {a: b for a, b in os.environ.items() if not a.startswith(("CARGO", "RUST"))}; env["XDG_CACHE_HOME"] = S + "/xdg"; a = ["-Cincremental=" + c] if mode == "debug" else ["-Copt-level=3", "-Cembed-bitcode=no"]
    if mode != "debug": env.update(RUSTC_MODULE_CACHE=c, RUSTC_RELEASE_GRAPH="1")
    r = subprocess.run([R, "--crate-name", "w", "--edition=2021", "w.rs", "--emit=link", "-Cmetadata=abc", "-Cdebuginfo=1", "--out-dir", S + "/o", *a], cwd=S, env=env, capture_output=True, text=True); return r.returncode, r.stderr, hashlib.md5(open(S + "/o/w", "rb").read()).hexdigest() if r.returncode == 0 else None
propre = lambda e: "\n\n".join(b for b in re.sub(r"warning: \d+ warnings? emitted\n*", "", e).strip().split("\n\n") if "incremental compilation" not in b and "dep-graph" not in b and "dep graph" not in b and "query-cache" not in b)
for mode in ("debug", "release"):
    for nom in ("query-cache.bin", "query-cache-base.bin", "dep-graph.bin", "dep-graph-base.bin", "work-products.bin"):
        for quoi in ("effacé", "vidé", "coupé au milieu", "coupé à la fin"):
            for change in (0, 1):
                c = S + "/c"; shutil.rmtree(c, ignore_errors=True); source(1); go(mode, c); source(2); go(mode, c); ch = glob.glob(c + "/**/" + nom, recursive=True)
                if not ch: continue
                for f in ch:
                    s = open(f, "rb").read(); os.unlink(f)
                    if quoi != "effacé": open(f, "wb").write(b"" if quoi == "vidé" else s[:len(s) // 2] if quoi.endswith("milieu") else s[:-9])
                source(2 + change); r = go(mode, c); r2 = go(mode, c); shutil.rmtree(c); v = go(mode, c); n += 1; pb = [q for q, x in (("échec", r[0] or r2[0]), ("messages", propre(r[1]) != propre(v[1]) or propre(r2[1]) != propre(v[1])), ("programme", mode == "release" and not r[2] == r2[2] == v[2]), ("bavard", mode == "release" and r[1] != v[1])) if x]
                if pb: mal += 1; print(f"ÉCART {mode}, {nom} {quoi}, {'modifié' if change else 'sans changement'} : {', '.join(pb)}"); print("   " + "\n   ".join([l for l in (r[1] + r2[1]).splitlines() if l.strip()][:6])[:700])
print(f"{n} cas, {mal} écarts"); mal or shutil.rmtree(S); sys.exit(bool(mal))
