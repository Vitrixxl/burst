#!/usr/bin/env python3
"""lignes-essais.py <chaîne> [simple|corps] : après une ligne ajoutée ou retirée, chaque essai connaît sa vraie ligne (`--list --format json`), comme à froid ; sans image, puis avec RUSTC_IMAGE=always. Dit si l'image a servi.
Par défaut, un essai contient `line!()` ; `simple` : aucun ; `corps` : c'est le corps d'un essai qui change, pas une fonction ordinaire."""
import json, os, random, re, shutil, subprocess, sys, tempfile
R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); T = f"{R}/tc/{sys.argv[1]}/bin/rustc"; mal = n = servi = 0
GENRE = sys.argv[2] if len(sys.argv) > 2 else ""
def source(k):
    if GENRE == "corps": return base(0).replace("assert_eq!(a(4), 4 + 1);", "assert_eq!(a(4), 4 + 1);\n" + "        std::hint::black_box(4);\n" * k).replace('panic!("ligne {}", line!())', 'panic!("fixe")')
    return base(k).replace('panic!("ligne {}", line!())', 'panic!("fixe")') if GENRE else base(k)
def base(k): return "fn a(x: u32) -> u32 {\n" + "    std::hint::black_box(x);\n" * k + "    x + 1\n}\n#[cfg(test)]\nmod tests {\n    use super::*;\n" + "".join(f"    #[test]\n    fn e{i}() {{\n        assert_eq!(a({i}), {i} + 1);\n    }}\n" for i in range(5)) + "    #[test]\n    #[should_panic]\n    fn panique() {\n        a(1);\n        panic!(\"ligne {}\", line!());\n    }\n}\n"
for image in (None, "always"):
    d = tempfile.mkdtemp(prefix="lignes-", dir=R + "/target"); al = random.Random(1); log = d + "/image.log"
    try:
        for pas in range(12):
            open(d + "/l.rs", "w").write(source(al.randrange(6))); r = []
            for inc, sortie in ((d + "/inc", d + "/a"), (d + "/froid", d + "/b")):
                env = {**os.environ, "RUSTC_IMAGE_LOG": log}; env.pop("RUSTC_BOOTSTRAP", None)
                if image and inc.endswith("inc"): env["RUSTC_IMAGE"] = image
                c = subprocess.run([T, "--crate-name", "l", "--edition=2024", "--error-format=json", "--test", d + "/l.rs", "-Clinker-features=-lld", "-Cembed-bitcode=no", "-Cincremental=" + inc, "-o", sortie], env=env, capture_output=True, text=True, cwd=d)
                assert c.returncode == 0, c.stderr[-2000:]
                e = {**os.environ, "RUSTC_BOOTSTRAP": "1", "RUST_BACKTRACE": "0"}; l = subprocess.run([sortie, "-Zunstable-options", "--list", "--format", "json"], env=e, capture_output=True, text=True).stdout
                p = subprocess.run([sortie, "--nocapture", "--test-threads=1"], env=e, capture_output=True, text=True); r.append((sorted(x for x in l.splitlines() if '"test"' in x), re.findall(r"l\.rs:\d+:\d+|ligne \d+", p.stderr)))
            shutil.rmtree(d + "/froid", ignore_errors=True); n += 1; assert len(r[0][0]) >= 6 and "start_line" in r[0][0][0], r[0]
            if r[0] != r[1]: mal += 1; print(f"image={image} pas {pas} : ÉCART\n  {r[0][0][0]} {r[0][1]}\n  {r[1][0][0]} {r[1][1]}   <- à froid")
        if image and os.path.exists(log): import collections; print("journal :", collections.Counter(re.sub(r"[\\d.]+", "N", l.split(" ", 1)[1].strip()) for l in open(log) if " " in l).most_common(14))
        if image: servi = open(log).read().count("updated after") if os.path.exists(log) else 0
    finally: shutil.rmtree(d, ignore_errors=True)
print(f"{n} builds comparés à un build à froid, {mal} écarts ; faits à partir de l'image : {servi} sur 12"); sys.exit(bool(mal))
