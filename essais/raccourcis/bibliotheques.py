#!/usr/bin/env python3
"""bibliotheques.py <référence> <chaîne> [crates…] : les crates connues de crates.py et leurs essais, vérifiées (cargo check) par les deux chaînes : mêmes messages ? La seconde avec RUSTC_CHECK_SHORTCUTS=1, puis sans."""
import os, re, shutil, subprocess, sys, tarfile, urllib.request, json
R = os.path.expanduser(os.environ.get("BANC", "~/.cache/rustc-rapide")); ICI = os.path.dirname(os.path.abspath(__file__)); CRATES = next(p for p in (ICI + "/../bibliotheques/crates.py", ICI + "/crates.py") if os.path.exists(p)); ref, tc = sys.argv[1:3]
L = sys.argv[3:] or re.search(r'o\.crates or """(.*?)"""', open(CRATES).read(), re.S)[1].split()
T = f"{R}/essai/crates"; os.makedirs(T, exist_ok=True); UA = {"User-Agent": "essai-de-compilateur"}; J = f"{R}/logs/raccourcis-biblio.tsv"
if os.path.exists(J): os.remove(J)
def source(c):
    d = f"{T}/{c}"
    if os.path.isdir(d): return d
    i = {1: f"1/{c}", 2: f"2/{c}", 3: f"3/{c[0]}/{c}"}.get(len(c), f"{c[:2]}/{c[2:4]}/{c}")
    v = [json.loads(l) for l in urllib.request.urlopen(urllib.request.Request(f"https://index.crates.io/{i}", headers=UA), timeout=60).read().splitlines()]
    v = [x["vers"] for x in v if not x["yanked"] and "-" not in x["vers"]]; v = max(v, key=lambda x: [int(y) for y in re.findall(r"\d+", x.split("+")[0])]); f = f"{T}/{c}.crate"
    open(f, "wb").write(urllib.request.urlopen(urllib.request.Request(f"https://static.crates.io/crates/{c}/{c}-{v}.crate", headers=UA), timeout=120).read()); tarfile.open(f).extractall(T, filter="data"); os.rename(f"{T}/{c}-{v}", d); os.remove(f)
    p = d + "/Cargo.toml"; s = open(p).read(); open(p, "w").write(s + ("" if "[workspace]" in s else "\n[workspace]\n")); return d
def check(c, t, controle=False):
    d = source(c); lien = f"{R}/tc/actuelle-biblio"; os.path.lexists(lien) and os.unlink(lien); os.symlink(f"{R}/tc/{t}", lien)
    e = {**os.environ, "RUSTC": f"{lien}/bin/rustc", "RUSTC_WRAPPER": "", "CARGO_BUILD_RUSTC_WRAPPER": "", "CARGO_MAGASIN": "0", "CARGO_SEMIS": "0", "RUSTFLAGS": "--cap-lints=warn -Clinker-features=-lld", "CARGO_TARGET_DIR": f"{R}/target/biblio-{t}{'-c' if controle else ''}", "CARGO_HOME": f"{R}/cargo-home-biblio", "RUST_BACKTRACE": "0", "RUSTC_JOBS_FRONTEND": "1"}
    if controle: e |= {"RUSTC_CHECK_SHORTCUTS": "1", "RUSTC_CHECK_SHORTCUTS_LOG": J}
    try: q = subprocess.run(["nice", "-n", "19", "ionice", "-c3", os.environ.get("CARGO_ESSAI", f"{R}/tc/{ref}/bin/cargo"), "check", "--lib", "--bins", "--tests", "--keep-going", "--message-format=json", "-j", "4"], cwd=d, env=e, capture_output=True, text=True, errors="replace", timeout=1800)
    except subprocess.TimeoutExpired: return -1, ["TROP LONG"]
    m = []  # par unité : cargo dédoublonne les messages affichés selon l'ordre où les unités finissent
    for l in q.stdout.splitlines():
        x = json.loads(l) if l.startswith("{") else {}
        if x.get("reason") == "compiler-message": m.append(f"{x['target']['name']} {x['target']['kind']} : " + re.sub(r"target/biblio-[\w-]+", "target", x["message"]["rendered"]))
    return q.returncode, sorted(m) + re.findall(r"(?m)panicked at compiler/.*$", q.stderr)  # le nôtre, pas un script de build
n = ok = ecarts = msgs = 0
for c in L:
    try: a = check(c, ref); b = check(c, tc, True); b = check(c, tc) if a == b else b
    except Exception as x: print(f"· {c} : pas essayée : {x}", flush=True); continue
    n += 1; ok += a[0] == 0; msgs += len(a[1])
    if a != b or any("panicked" in m for m in b[1]):
        ecarts += 1; print(f"✗ {c} : codes {a[0]} {b[0]}, {len(set(a[1]) ^ set(b[1]))} messages différents", flush=True)
        for m in sorted(set(a[1]) ^ set(b[1]))[:3]: print("   ", "ref" if m in a[1] else "nous", m[:500].replace("\n", "\n        "), flush=True)
    elif a[0]: print(f"· {c} : ne compile avec aucune des deux, mêmes messages", flush=True)
print(f"{n} crates, {ok} compilent, {msgs} messages, {ecarts} écarts")
for t in (ref, tc, tc + "-c"): shutil.rmtree(f"{R}/target/biblio-{t}", ignore_errors=True)
sys.exit(ecarts > 0)
