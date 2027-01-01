#!/usr/bin/env python3
"""g-limites.py <chaîne> : le graphe en --release dans les cas limites. 1. build, test et build --release dans le même dossier ; 2. la limite commune à tous les graphes ; 3. des fichiers abîmés (coupés, effacés, octets changés).
Le programme doit toujours être celui d'un cache vide, et rien ne doit s'afficher en plus."""
import glob, hashlib, os, random, shutil, subprocess, sys
P = os.environ["PARTAGE"]; tc = sys.argv[1]; B = f"{P}/tc/{tc}/bin"; S = f"{P}/target/limites-{tc}"; shutil.rmtree(S, ignore_errors=True); os.makedirs(S); mal = 0
def crate(n, k, lib=40):
    d = f"{S}/{n}"; os.makedirs(d + "/src", exist_ok=True); open(d + "/Cargo.toml", "w").write(f'[package]\nname = "{n}"\nversion = "0.1.0"\nedition = "2021"\n[workspace]\n[profile.release]\ndebug = 1\n')
    m = f"fn inutile{k}() {{}}\n" + "".join(f"pub mod m{i} {{\n" + "".join(f"    #[inline(never)] pub fn f{j}(x: u64) -> u64 {{ let v: Vec<u64> = (0..x).map(|y| y * {i} + {j}{' + ' + str(k) if (i, j) == (3, 3) else ''}).collect(); let s: std::collections::HashMap<u64, String> = v.iter().map(|&y| (y, format!(\"{{y}}\"))).collect(); v[(x / 2) as usize] + s.len() as u64 }}\n" for j in range(6)) + "}\n" for i in range(lib))
    open(d + "/src/lib.rs", "w").write("\n" * (k % 5) + m + "#[test]\nfn essai() { assert!(m3::f3(4) > 0); }\n"); open(d + "/src/main.rs", "w").write(f"fn main() {{ println!(\"{{}}\", " + " + ".join(f"{n}::m{i}::f{i % 6}(5)" for i in range(lib)) + "); }\n"); return d
def go(d, *a, cible="t", **e):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("CARGO", "RUST"))}; env.update(RUSTC=B + "/rustc", CARGO_BUILD_RUSTC_WRAPPER="", CARGO_TARGET_DIR=f"{d}/{cible}", RUSTFLAGS="-Clinker-features=-lld", CARGO_MAGASIN="0", CARGO_SEMIS="0", CARGO_TERM_COLOR="never", CARGO_BUILD_JOBS="4", RUSTC_RELEASE_GRAPH="1", RUSTC_MODULE_CACHE_LOG=S + "/j", XDG_CACHE_HOME=S + "/cache", **e)
    open(S + "/j", "w").close(); r = subprocess.run([B + "/cargo", *(a or ("build",)), "--release"], cwd=d, env=env, capture_output=True, text=True); l = [x for x in r.stderr.splitlines() if x.strip() and not any(y in x for y in ("Compiling", "Finished", "Executable", "Blocking waiting for file lock"))]; j = [x.split("\t")[:2] for x in open(S + "/j")]
    return r.returncode, l, j.count(["graph", "found"]), j.count(["optimized", "made"]), r.stderr.count("Compiling")
md = lambda f: hashlib.md5(open(f, "rb").read()).hexdigest()
def verifie(quoi, d, n, r):
    """contre un cache vide, au même endroit"""
    global mal; x = md(f"{d}/t/release/{n}"); os.rename(d + "/t", d + "/garde"); v = go(d); y = md(f"{d}/t/release/{n}"); shutil.rmtree(d + "/t"); os.rename(d + "/garde", d + "/t"); ok = x == y and r[0] == 0 and r[1] == v[1]; mal += not ok; print(f"  {'pareil' if ok else 'ÉCART'} : {quoi} ; {r[2]} unités par le graphe, {r[3]} optimisées{' ; affiché : ' + ' | '.join(r[1])[:300] if r[1] != v[1] else ''}", flush=True)
graphes = lambda d: sorted(glob.glob(f"{d}/t/release/build/**/modules-*/graph/*/s-*[!k]", recursive=True))
print("1. build et test dans le même dossier"); d = crate("aa", 1); go(d)
for quoi, a in (("build, après build", ("build",)), ("test", ("test", "--no-run")), ("build, après test", ("build",)), ("test, après build", ("test", "--no-run"))): r = go(d, *a); print(f"  {quoi} : {r[4]} crates recompilées, {r[2]} unités par le graphe, {r[3]} optimisées ; dossiers : " + " ".join(sorted({x.split('/modules-')[1].split('/')[0] for x in graphes(d)})))
crate("aa", 2)
for quoi, a in (("une constante, build", ("build",)), ("puis test", ("test", "--no-run")), ("puis build", ("build",))): r = go(d, *a); print(f"  {quoi} : {r[4]} crates recompilées, {r[2]} unités par le graphe, {r[3]} optimisées")
verifie("build après tout ça", d, "aa", r)
print("2. la limite commune"); b = crate("bb", 1); go(b); print(f"  aa et bb : {len(graphes(d))} et {len(graphes(b))} graphes, {len(os.listdir(S + '/cache/rustc-graphs'))} liens"); c = crate("cc", 1); go(c, RUSTC_GRAPH_MAX="0")
n = (len(graphes(d)), len(graphes(b)), len(graphes(c)), len(os.listdir(S + "/cache/rustc-graphs"))); mal += n[0] + n[1] > 0 or n[2] == 0; print(f"  après cc avec une limite de 0 : aa {n[0]}, bb {n[1]}, cc {n[2]}, {n[3]} liens"); crate("bb", 2); verifie("bb sans son graphe, une constante", b, "bb", go(b)); crate("bb", 3); verifie("bb, encore une", b, "bb", go(b))
print("3. fichiers abîmés"); R = random.Random(5); k = 10
for t in range(int(os.environ.get("TOURS", "14"))):
    fs = [f for f in glob.glob(b + "/t/release/**/modules-*/**", recursive=True) if os.path.isfile(f) and not f.endswith(".lock")]; sorte = R.choice(["dep-graph-base.bin", "dep-graph.bin", "query-cache", ".unit", "module", "work-products", "metadata"])
    ch = [f for f in fs if (sorte in os.path.basename(f) if sorte != "module" else "/graph/" not in f)]
    if not ch: continue
    f = R.choice(ch); quoi = R.choice(["coupé", "effacé", "vidé"]); s = open(f, "rb").read(); os.unlink(f)
    if quoi != "effacé": open(f, "wb").write(s[:R.randrange(len(s) + 1)] if quoi == "coupé" else b"")
    k += 1; crate("bb", k); r = go(b); verifie(f"{os.path.basename(f)[:28]} {quoi}", b, "bb", r)
    if r[0]: print("   " + "\n   ".join(r[1][:12]))
print(f"{mal} écarts"); mal or shutil.rmtree(S); sys.exit(bool(mal))
