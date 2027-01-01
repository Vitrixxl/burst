#!/usr/bin/env python3
"""g-bit.py <chaîne> [essais] [graine] : un seul bit changé au hasard dans un fichier du cache ou du graphe d'une crate en -O (modules, objets, noms, graphe, résultats, .unit…), puis un build, avec ou sans modification. Il doit réussir sans rien dire de plus
et donner le programme d'un build neuf ; celui d'après aussi. CONTRE=1 : ne change rien, pour vérifier que l'essai reprend bien du travail."""
import collections, glob, hashlib, os, random, re, shutil, subprocess, sys
P = os.environ["PARTAGE"]; tc = sys.argv[1]; N = int(sys.argv[2]) if len(sys.argv) > 2 else 200; A = random.Random(int(sys.argv[3]) if len(sys.argv) > 3 else 1); R = f"{P}/tc/{tc}/bin/rustc"; S = f"{P}/target/bit-{tc}-{sys.argv[3] if len(sys.argv) > 3 else 1}"; shutil.rmtree(S, ignore_errors=True); os.makedirs(S + "/o"); C = S + "/c"
def source(k): open(S + "/b.rs", "w").write("fn inutile() {}\n" + "\n" * (k % 3) + "".join(f"mod m{i} {{\n" + "".join(f"    #[inline(never)] pub fn f{j}(x: u64) -> u64 {{ let v: Vec<u64> = (0..x).map(|y| y * {i} + {j}{f' + {k}' if (i, j) == (k % 12, 1) else ''}).collect(); let s: std::collections::HashMap<u64, String> = v.iter().map(|&y| (y, format!(\"{{y}}\"))).collect(); v[(x / 2) as usize] + s.len() as u64 }}\n" for j in range(3)) + "}\n" for i in range(12)) + "fn main() { println!(\"{}\", " + " + ".join(f"m{i}::f{i % 3}(5)" for i in range(12)) + "); }\n")
def go():
    env = {a: b for a, b in os.environ.items() if not a.startswith(("CARGO", "RUST"))}; env.update(XDG_CACHE_HOME=S + "/xdg", RUSTC_MODULE_CACHE=C, RUSTC_RELEASE_GRAPH="1", RUSTC_MODULE_CACHE_LOG=S + "/j"); open(S + "/j", "w").close()
    r = subprocess.run([R, "--crate-name", "b", "--edition=2021", "b.rs", "--emit=dep-info,metadata,link", "-Cmetadata=abc", "-Copt-level=3", "-Cembed-bitcode=no", "-Cdebuginfo=1", "-Ccodegen-units=16", "-Clinker-features=-lld", "--out-dir", S + "/o"], cwd=S, env=env, capture_output=True, text=True)
    j = collections.Counter(tuple(l.split("\t")[:2]) for l in open(S + "/j")); return r.returncode, r.stderr, hashlib.md5(open(S + "/o/b", "rb").read()).hexdigest() if r.returncode == 0 else None, j["graph", "found"]
neuf = {}
for k in (1, 2, 3, 4): shutil.rmtree(C, ignore_errors=True); source(k); neuf[k] = go()[:3]
if any(x[0] for x in neuf.values()): sys.exit(neuf[1][1])
shutil.rmtree(C); [(source(k), go()) for k in (1, 2)]; shutil.copytree(C, S + "/etat"); mal = repris = 0; ou = collections.Counter(); quoi = collections.Counter(); sorte = lambda f: "module, objet ou noms" if "/graph/" not in f else re.sub(r"^.*\.unit$", "x.unit", os.path.basename(f))
for t in range(N):
    shutil.rmtree(C); shutil.copytree(S + "/etat", C); fs = [f for f in glob.glob(C + "/**", recursive=True) if os.path.isfile(f) and os.path.getsize(f) and not f.endswith((".lock", ".rmeta", ".txt"))]; s = A.choice(sorted({sorte(f) for f in fs})); f = A.choice([f for f in fs if sorte(f) == s]); b = bytearray(open(f, "rb").read()); p = A.randrange(len(b))
    if not os.environ.get("CONTRE"): b[p] ^= 1 << A.randrange(8)
    open(f, "wb").write(b); ou[s] += 1
    for k in (A.choice([2, 3]), 4): source(k); r = go(); repris += r[3]; pb = "échec" if r[0] else "messages" if r[1] != neuf[k][1] else "programme" if r[2] != neuf[k][2] else ""; mal += bool(pb); quoi[f"{pb}, {s}"] += bool(pb); pb and print(f"ÉCART {pb} : {s}, octet {p} sur {len(b)} ; " + " | ".join(l for l in r[1].splitlines() if l.strip() and "inutile" not in l)[:260], flush=True)
print(f"{N} bits changés ({dict(ou)}), {repris} unités reprises par le graphe, {mal} écarts {dict(+quoi)}"); mal or shutil.rmtree(S); sys.exit(bool(mal))
