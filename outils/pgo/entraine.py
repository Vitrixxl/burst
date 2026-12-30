#!/usr/bin/env python3
"""entraine.py <chaîne> pgo|bolt [groupe] : fait compiler les projets de bench/ par une chaîne instrumentée, dans les proportions de l'usage courant.
Backend hybride et LLVM, à froid et après une modification ; un peu de release.
Un groupe (hub, fleet, apps, natif, release) ne fait que lui, dans son propre dossier : ils peuvent tourner ensemble, ou se refaire seuls."""
import os, shutil, subprocess, sys, time
R = os.path.expanduser("~/.cache/rustc-rapide"); sys.path.insert(0, R)
__file__ = R + "/bench.py"  # bench.py cherche projets.json à côté de lui
src = open(R + "/bench.py").read().rsplit("main()", 1)[0]; exec(src)
tc, mode = sys.argv[1:3]; G = sys.argv[3] if len(sys.argv) > 3 else None; TC = f"{R}/tc/{tc}/bin"
TGT = f"{R}/target/entraine-{tc}" + (f"-{G}" if G else ""); shutil.rmtree(TGT, ignore_errors=True)
base = {**os.environ, "CARGO_BUILD_RUSTC_WRAPPER": "", "CARGO_NET_OFFLINE": "true", "RUSTC": TC + "/rustc", "RUSTDOC": TC + "/rustdoc", "RUSTFLAGS": "-Clinker-features=-lld"}
if mode == "pgo":  # quelques fichiers fusionnés au fil de l'eau, plutôt qu'un gros fichier par processus
    base["LLVM_PROFILE_FILE"] = f"{R}/final/raw/%8m.profraw"
LLVM = {"RUSTC_DEV_BACKEND": "llvm"}; J1 = {"RUSTC_JOBS_FRONTEND": "1"}
def go(nom, p, args, env={}, exe="cargo"):
    P = PROJ[p]; t = time.monotonic(); e = {**base, **env, "CARGO_TARGET_DIR": f"{TGT}/{p}"}
    r = subprocess.run([f"{TC}/{exe}", *args], cwd=f"{B}/{P['dir']}", env=e, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
    print(f"{nom:34} {time.monotonic()-t:7.1f} s", flush=True)
    if r.returncode: sys.exit(f"ÉCHEC {nom}\n{r.stderr[-3000:]}")
def inc(nom, p, args, n, env={}):
    f = f"{B}/{PROJ[p]['dir']}/{PROJ[p]['edit']}"
    try:
        for i in range(n + 1): edit(f, 7000 + i); go(f"{nom} {i}", p, args, env)
    finally: edit(f, None)
def vide(p): shutil.rmtree(f"{TGT}/{p}", ignore_errors=True)
def groupe(n): return G in (None, n)
if mode == "pgo":
    if groupe("hub"): go("hub dev hybride", "hub", ["build"]); inc("hub dev hybride inc", "hub", ["build"], 2); inc("hub check inc", "hub", ["check"], 3); vide("hub")
    if groupe("fleet"):
        go("fleet dev llvm", "fleet", ["build"], LLVM); inc("fleet dev llvm inc", "fleet", ["build"], 1, LLVM); inc("fleet dev hybride inc", "fleet", ["build"], 2, J1)
        inc("fleet check inc", "fleet", ["check"], 2); vide("fleet")
    if groupe("apps"): go("apps dev hybride", "apps", ["build"], J1); inc("apps dev inc", "apps", ["build"], 2); inc("apps check inc", "apps", ["check"], 2, J1); vide("apps")
    if groupe("natif"): go("natif check", "natif", ["check"]); inc("natif dev hybride inc", "natif", ["build"], 2); vide("natif")
    if groupe("release"): go("hub release", "hub", ["build", "--release"]); vide("hub")
else:  # bolt : l'instrumentation coûte cher, on prend le cœur
    go("hub dev hybride", "hub", ["build"]); inc("hub dev hybride inc", "hub", ["build"], 1); inc("hub check inc", "hub", ["check"], 1); vide("hub")
    go("fleet check", "fleet", ["check"], J1); inc("fleet check inc", "fleet", ["check"], 1); inc("fleet dev llvm inc", "fleet", ["build"], 1, LLVM); vide("fleet")
shutil.rmtree(TGT, ignore_errors=True)
