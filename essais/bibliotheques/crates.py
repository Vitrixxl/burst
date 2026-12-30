#!/usr/bin/env python3
"""crates.py <chaîne> [-j N] [crates…] : les essais de crates connues de crates.io, compilés sans optimisation ; en cas d'échec, les mêmes avec LLVM pour savoir si c'est nous."""
import argparse, concurrent.futures as cf, os, re, shutil, subprocess, tarfile, urllib.request, json
R = os.path.expanduser("~/.cache/rustc-rapide"); a = argparse.ArgumentParser(); a.add_argument("tc"); a.add_argument("crates", nargs="*"); a.add_argument("-j", type=int, default=3); a.add_argument("--jobs", type=int, default=4); o = a.parse_args()
L = o.crates or """num-bigint num-integer num-rational memchr sha2 sha1 md-5 blake2 aes chacha20 poly1305 crc32fast hashbrown indexmap smallvec arrayvec bytes itertools ryu itoa half
 zerocopy bytemuck serde_json regex-automata regex aho-corasick fixedbitset petgraph rand rand_chacha uuid base64 hex semver url percent-encoding unicode-segmentation bstr byteorder either
 crossbeam-channel crossbeam-epoch crossbeam-deque rayon parking_lot dashmap once_cell slab generational-arena bumpalo typed-arena ordered-float rust_decimal fastrand simdutf8 ahash twox-hash
 siphasher subtle curve25519-dalek k256 miniz_oxide flate2 adler2 lz4_flex snap nom winnow logos time chrono textwrap strsim heck unicode-normalization encoding_rs httparse http
 tinyvec bitvec bitflags ndarray nalgebra glam ethnum futures-util tokio-util fancy-regex lexical-core minimal-lexical fast-float2 wide safe_arch matrixmultiply primal-sieve""".split()
T = f"{R}/essai/crates/sources"; os.makedirs(T, exist_ok=True); UA = {"User-Agent": "essai-de-compilateur"}
def source(c):
    d = f"{T}/{c}"
    if os.path.isdir(d): return d
    q = [c[:1], c][len(c) > 3:] if False else None; i = {1: f"1/{c}", 2: f"2/{c}", 3: f"3/{c[0]}/{c}"}.get(len(c), f"{c[:2]}/{c[2:4]}/{c}")
    v = [json.loads(l) for l in urllib.request.urlopen(urllib.request.Request(f"https://index.crates.io/{i}", headers=UA)).read().splitlines()]
    v = [x["vers"] for x in v if not x["yanked"] and "-" not in x["vers"]]; v = max(v, key=lambda x: [int(y) for y in re.findall(r"\d+", x.split("+")[0])]); f = f"{T}/{c}.crate"
    open(f, "wb").write(urllib.request.urlopen(urllib.request.Request(f"https://static.crates.io/crates/{c}/{c}-{v}.crate", headers=UA)).read()); tarfile.open(f).extractall(T, filter="data"); os.rename(f"{T}/{c}-{v}", d); os.remove(f)
    p = d + "/Cargo.toml"; s = open(p).read(); open(p, "w").write(s + ("" if "[workspace]" in s else "\n[workspace]\n")); return d
def essai(c, llvm):
    d = f"{R}/target/crates/{c}-sources"; shutil.rmtree(d, ignore_errors=True); shutil.copytree(source(c), d)  # des essais réécrivent leurs fichiers
    e = {**os.environ, "RUSTC": f"{R}/tc/{o.tc}/bin/rustc", "RUSTDOC": "/bin/true", "RUSTC_WRAPPER": "", "CARGO_BUILD_RUSTC_WRAPPER": "", "CARGO_MAGASIN": "0", "CARGO_SEMIS": "0", "RUSTFLAGS": "--cap-lints=warn -Clinker-features=-lld", "CARGO_TARGET_DIR": f"{R}/target/crates/{c}{'-llvm' if llvm else ''}", "CARGO_HOME": f"{R}/cargo-home-biblio", **({"RUSTC_DEV_BACKEND": "llvm"} if llvm else {})}
    try: q = subprocess.run(["nice", "-n", "19", f"{R}/tc/{o.tc}/bin/cargo", "test", "--lib", "--bins", "--tests", "--no-fail-fast", "-j", str(o.jobs)], cwd=d, env=e, capture_output=True, text=True, errors="replace", timeout=1500); t = q.stdout + q.stderr
    except subprocess.TimeoutExpired as x: t = ((x.stdout or b"") + (x.stderr or b"")).decode(errors="replace") + "\nTROP LONG"
    open(f"{T}/{c}{'-llvm' if llvm else ''}.log", "w").write(t); shutil.rmtree(e["CARGO_TARGET_DIR"], ignore_errors=True); shutil.rmtree(d, ignore_errors=True)
    ok = sum(map(int, re.findall(r"test result: \S+ (\d+) passed", t))); ko = sorted(set(re.findall(r"(?m)^test (\S+) (?:- should panic )?\.\.\. FAILED", t)) | set(re.findall(r"(?m)^error: test failed.*|^error(?:\[E\d+\])?: .*|TROP LONG|signal: .*", t))); return ok, ko
def un(c):
    try: ok, ko = essai(c, False)
    except Exception as x: return c, 0, [], f"pas essayée : {x}"
    if not ko: return c, ok, [], ""
    ok2, ko2 = essai(c, True); n = [x for x in ko if x not in ko2]; return c, ok, n, "" if n else f"mêmes échecs avec LLVM ({len(ko)}), {ok} réussis contre {ok2}"
tot = mal = faites = 0
with cf.ThreadPoolExecutor(o.j) as x:
    for c, ok, n, note in x.map(un, L):
        tot += ok; faites += ok > 0; mal += bool(n)
        if n or note: print(f"{'✗' if n else '·'} {c} : {ok} réussis ; {note or '; '.join(n)[:400]}", flush=True)
print(f"{o.tc} : {faites} crates sur {len(L)}, {tot} essais réussis, {mal} crates avec un échec propre à Cranelift")
