#!/usr/bin/env python3
"""corpus.py <chaîne> [-j N] [--mode check|check-inc|build|build-inc|test|release|release-graphe] [--fils n] [--part i/n] [filtre] : chaque fichier de tests/ui compilé comme Cargo le ferait
(JSON, notifications, métadonnées), par la chaîne et par l'officiel : mêmes messages, dans le même ordre, et même code. tests/ui ne passe pas par ces chemins-là.
release-graphe : --release deux fois de suite à travers le cache des unités et le graphe ; la référence est l'officiel à froid, sans incrémental.
Trois fichiers, `ident-from-macro-expansion.rs` dans associated-types/, methods/ et structs/ : en incrémental, l'officiel perd une note dans une macro. Chez nous elle reste partout, comme à froid. Dans check-inc et build-inc, ce n'est pas un écart à corriger.
Et `derives/default/multiple-defaults.rs`, en incrémental et dans release-graphe : deux erreurs du même enum dans l'autre ordre, parce que les `derive` attendent les attributs comme `#[default]`. Laissé : sinon tous les `derive` seraient refaits dès qu'une ligne bouge."""
import argparse, collections, difflib, concurrent.futures as cf, json, os, re, shutil, subprocess, sys
R = os.path.expanduser("~/.cache/rustc-rapide"); a = argparse.ArgumentParser(); a.add_argument("tc"); a.add_argument("filtre", nargs="?", default=""); a.add_argument("-j", type=int, default=6)
a.add_argument("--mode", default="check"); a.add_argument("--part", default="0/1"); a.add_argument("--ref", default="1.100.1"); a.add_argument("-v", action="store_true"); a.add_argument("--fils", help="nombre de fils du frontal de la chaîne : sans lui, un seul hors incrémental"); a.add_argument("--source", default=f"{R}/src/moins-src/tests/ui"); o = a.parse_args()
i, n = map(int, o.part.split("/")); W = f"/dev/shm/corpus-{o.tc}-{o.mode}-{o.fils or 0}-{i}"; shutil.rmtree(W, ignore_errors=True); os.makedirs(W)
E = {k: v for k, v in os.environ.items() if not k.startswith(("CARGO", "RUST"))} | {"RUSTC_BOOTSTRAP": "1", "RUST_BACKTRACE": "0", "RUSTC_ICE": "0"}
F = sorted(os.path.join(d, f) for d, _, fs in os.walk(o.source) for f in fs if f.endswith(".rs") and "/auxiliary" not in d and o.filtre in os.path.join(d, f))[i::n]
if os.environ.get("LISTE"): L = {l.split()[1] for l in open(os.environ["LISTE"]) if l.startswith(("MESSAGES", "CODE", "PLANTAGE", "LONG", "RATÉ", "ARTEFACT", "ordre"))}; F = [f for f in F if os.path.relpath(f, o.source) in L]  # ceux qui différaient dans un passage d'avant
EMIT = {"build-inc": "dep-info,metadata,link", "check": "dep-info,metadata", "check-inc": "dep-info,metadata", "build": "dep-info,metadata,link", "test": "dep-info,metadata", "release": "dep-info,metadata,link", "release-graphe": "dep-info,metadata,link"}[o.mode]
def net(t, s): return re.sub(r"randomization_seed: \d+", "randomization_seed: N", re.sub(r"DefId\((\d+):\d+ ~ (\w+)\[\w+\]", r"DefId(\1:N ~ \2", re.sub(r"long-type-\d+\.txt", "long-type.txt", net3(t, s))))
def net3(t, s): return re.sub(r"(?m)^ *(=|\|)? *= note: this compiler was built on.*\n", "", re.sub(r"/(?:rustc|RUST)/(?:\w{40}/)?library/", "library/", net2(t, s)))
def net2(t, s): return re.sub(r"╾─*ALLOC[^╼]*╼", "╾ALLOC╼", re.sub(r"\balloc\d+", "ALLOC", net1(t, s)))
def net1(t, s): return re.sub(r"/[^ ]*?/(?:lib/rustlib/src/rust|rustc-dev/\w+|rustc/\w+)/", "/RUST/", re.sub(r"\x1b\[[0-9;]*m", "", s).replace(f"{R}/tc/{t}/", "/TC/").replace(f"-{t}/o/", "-X/o/"))
def un(t, f, k):
    s = open(f, errors="replace").read(); ed = re.search(r"//@\s*(?:\[\w+\]\s*)?edition:\s*(\d+)", s); fl = re.search(r"//@\s*compile-flags:(.*)", s); d = f"{W}/{k}-{t}"; os.makedirs(d + "/o")
    plus = [x for x in (fl[1].split() if fl else []) if x.startswith(("-Z", "-A", "-W", "-D", "--cfg", "-F")) and "=" in x + "=" and not re.search(r"-Z(?:unpretty|print|dump|threads|parse-only|time|treat|track|no-codegen|self-profile|query|ui-testing|incremental|sanitizer)", x) and x not in ("-Z", "-A", "-W", "-D", "--cfg", "-F")]
    inc = ["-Cincremental=" + d + "/inc"] if o.mode in ("check-inc", "build-inc") else []; r = []
    G = {"RUSTC_MODULE_CACHE": d + "/cache", "RUSTC_RELEASE_GRAPH": "1", "RUSTC_MODULE_CACHE_LOG": f"{W}/journal-{t}"} if o.mode == "release-graphe" and t == o.tc else {}  # seulement chez nous : l'officiel n'a pas de cache
    for _ in range(2 if inc or o.mode == "release-graphe" else 1):
        try: q = subprocess.run(["nice", "-n", "39", f"{R}/tc/{t}/bin/rustc", "--crate-name", "x", f"--edition={ed[1] if ed else 2015}", f, "--error-format=json", "--json=diagnostic-rendered-ansi,artifacts,future-incompat", "--crate-type", "lib", f"--emit={EMIT}", "-Cembed-bitcode=no", "-Cdebuginfo=2", "--out-dir", d + "/o", *inc, *(["--test"] if o.mode == "test" else ["-Copt-level=3", "-Cdebuginfo=0", "-Cstrip=debuginfo"] if o.mode.startswith("release") else []), *plus], capture_output=True, text=True, errors="replace", env=E | G | ({"XDG_CACHE_HOME": W} if G else {}) | ({"RUSTC_JOBS_FRONTEND": o.fils} if o.fils and t == o.tc else {}), timeout=60, stdin=subprocess.DEVNULL, cwd=W)
        except subprocess.TimeoutExpired: r.append(("LONG", [])); continue
        M = []
        for l in q.stderr.splitlines():
            try: j = json.loads(l)
            except ValueError: M.append("BRUT " + net(t, re.sub(r"\(\d+\)", "()", l))); continue
            if "artifact" in j: M.append("ARTEFACT " + j["emit"])
            elif "rendered" in j: M.append(net(t, j["rendered"]))
        r.append((q.returncode, M))
    shutil.rmtree(d, ignore_errors=True); return r
def cas(x):
    k, f = x
    try: a, b = un(o.tc, f, k), un(o.ref, f, k)
    except Exception as e: return f, "RATÉ", str(e)[:200]
    if a == b: return f, "pareil", b[0][0]
    if any(m.startswith("BRUT") and "panicked" in m for r in b for m in r[1]) : return f, "l'officiel plante aussi" if any(m.startswith("BRUT") and "panicked" in m for r in a for m in r[1]) else "l'officiel plante, pas nous", ""
    if any(m.startswith("BRUT") and "panicked" in m for r in a for m in r[1]): return f, "PLANTAGE", next(m for r in a for m in r[1] if "panicked" in m)[:160]
    if [x[0] for x in a] != [x[0] for x in b]: return f, "CODE", f"{[x[0] for x in a]} au lieu de {[x[0] for x in b]}"
    art = [[m for m in r[1] if m.startswith("ARTEFACT")] for r in a] != [[m for m in r[1] if m.startswith("ARTEFACT")] for r in b]
    A, B = [[m for m in r[1] if not m.startswith("ARTEFACT")] for r in a], [[m for m in r[1] if not m.startswith("ARTEFACT")] for r in b]
    if A == B: return f, "ARTEFACT" if art else "ordre des artefacts", ""
    # la première de chaque sorte dit que le lint est actif par défaut : elle change avec l'ordre
    nu = lambda r: sorted("\n".join(l for l in m.split("\n") if "on by default" not in l and l.strip() not in ("", "|")) for m in r)
    if [nu(x) for x in A] == [nu(x) for x in B]: return f, "ordre des messages", ""
    d = difflib.unified_diff("\n".join(m for r in B for m in r).split("\n"), "\n".join(m for r in A for m in r).split("\n"), lineterm="", n=0)
    return f, "MESSAGES", " ¶ ".join(x[:160] for x in d if not x.startswith(("---", "+++", "@@")))[:900]
C = collections.Counter(); V = collections.defaultdict(list)
with cf.ThreadPoolExecutor(o.j) as x:
    for f, q, d in x.map(cas, enumerate(F)):
        C[q] += 1
        if q != "pareil": V[q].append((os.path.relpath(f, o.source), d))
if o.mode == "release-graphe": print("traversé :", dict(collections.Counter(tuple(l.split("\t")[:2]) for l in open(f"{W}/journal-{o.tc}") if not l.startswith(("unit", "changed", "outside", "cut"))).most_common(8)))
shutil.rmtree(W, ignore_errors=True)
for q, l in V.items():
    for f, d in l[:None if o.v or q.isupper() else 4]: print(f"{q} {f} {d}"[:1100 if o.v else 260])
print(f"{o.tc} {o.mode} {o.part} : {len(F)} fichiers ; " + ", ".join(f"{v} {k}" for k, v in C.most_common()))
