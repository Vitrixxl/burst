#!/usr/bin/env python3
"""disque.py <chaîne> <projet> <fichier.rs> --ou <dossier> [-n N] [--cpus 0-4] [--quoi constante|ligne|grandit|mélange] [-- args cargo] : une modification puis un build, avec et sans correction des
programmes, chacun dans sa cible, en alternance, sur un vrai disque. Temps, instructions, octets écrits (ceux des processus, moins ce qui est effacé avant d'être écrit), secteurs du disque après `sync`
(toute la machine : à lire quand elle est calme), place prise. Le projet doit être une copie."""
import argparse, os, re, shutil, subprocess, sys, time, statistics as st
i = sys.argv.index("--") if "--" in sys.argv else len(sys.argv); plus = sys.argv[i+1:] or ["build"]
a = argparse.ArgumentParser(); a.add_argument("chaine"); a.add_argument("projet"); a.add_argument("fichier"); a.add_argument("--ou", required=True); a.add_argument("-n", type=int, default=5); a.add_argument("--cpus", default="0-4"); a.add_argument("-j", default="5"); a.add_argument("--quoi", default="constante"); a.add_argument("--garde", action="store_true"); a.add_argument("--nice", default="19"); a.add_argument("--semis", action="store_true")
o = a.parse_args(sys.argv[1:i]); R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); T = f"{R}/tc/{o.chaine}/bin"
base = {k: v for k, v in os.environ.items() if not k.startswith(("CARGO", "RUST"))}; os.makedirs(o.ou, exist_ok=True)
# mold se détache, et ce qu'il écrit alors ne serait compté nulle part
if os.path.exists(f"{R}/tc/{o.chaine}/lib/libgit2.so.1.9"): base["LD_LIBRARY_PATH"] = f"{R}/tc/{o.chaine}/lib"  # Cargo construit sur une autre machine
cc = o.ou + "/cc"; open(cc, "w").write(f'#!/bin/sh\nexec {os.path.expanduser("~/.cargo/cc-rapide")} "$@" -Wl,--no-fork\n'); os.chmod(cc, 0o755)
base.update(RUSTC=f"{T}/rustc", CARGO_BUILD_RUSTC_WRAPPER="", CARGO_NET_OFFLINE="true", CARGO_TERM_COLOR="never", CARGO_MAGASIN="0", CARGO_SEMIS="0", CARGO_BUILD_JOBS=o.j, RUSTFLAGS="-Clinker-features=-lld", CARGO_TARGET_X86_64_UNKNOWN_LINUX_GNU_LINKER=cc)
def cible(m): return f"{o.ou}/{m}"
p = f"{o.projet}/{o.fichier}"; src = open(p).read(); m = re.search(r"\n(?:pub(?:\([a-z]+\))? )?(?:async )?fn [^\n;]*\{\n", src); k = int(time.time()) % 10**7 * 10
def modifie(quoi):
    global k; k += 1; tete, corps = "", f"\n    std::hint::black_box({k}u64);"
    if quoi == "ligne": tete = "// une ligne\n" * (k % 5 + 1)
    if quoi == "grandit": corps += "".join(f'\n    if std::hint::black_box(false) {{ eprintln!("{x} {k} {{}}", {x}); }}' for x in range(k % 7))
    open(p, "w").write(tete + src[:m.end()-1] + corps + src[m.end()-1:])
def io(): d = dict(l.split(": ") for l in open("/proc/self/io").read().splitlines()); return int(d["write_bytes"]) - int(d["cancelled_write_bytes"])
dev = os.stat(o.ou).st_dev; f = subprocess.run(["findmnt", "-no", "SOURCE", "-T", o.ou], capture_output=True, text=True).stdout.split("[")[0].strip(); disque = os.path.basename(os.path.realpath(f))
def secteurs(): return next((int(l.split()[9]) * 512 for l in open("/proc/diskstats") if l.split()[2] == disque), 0)
def build(mode, avec_sync=True):
    e = dict(base, CARGO_TARGET_DIR=cible(mode), CARGO_RACCORD="0" if mode == "sans" else "1", CARGO_RACCORD_LOG=f"{o.ou}/journal-{mode}"); open(f"{o.ou}/journal-{mode}", "w").close()
    if avec_sync: os.sync()
    x, y = io(), secteurs(); r = subprocess.run(["nice", "-n", o.nice, "ionice", "-c3", "taskset", "-c", o.cpus, R + "/compte", f"{T}/cargo", *plus], cwd=o.projet, env=e, capture_output=True, text=True); assert r.returncode == 0, r.stderr[-2500:]
    z = io() - x
    if avec_sync: os.sync()
    g, t, c = map(float, re.search(r"COMPTE ([\d.]+) Gi  mur ([\d.]+) s  cpu ([\d.]+)", r.stderr).groups()); j = open(f"{o.ou}/journal-{mode}").read(); return dict(G=g, s=t, cpu=c, Mo=z / 1e6, disque=(secteurs() - y) / 1e6, corriges=j.count("\tpatched\t"), relies=j.count("\tlinked\t"))
def place(d):
    vus = {}; etat = 0
    for r, _, fs in os.walk(d):
        for f in fs: s = os.lstat(f"{r}/{f}"); vus.setdefault(s.st_ino, [s.st_blocks * 512, []])[1].append(r + "/")
    return sum(v[0] for v in vus.values()) / 1e6, sum(v[0] for v in vus.values() if all("/raccord-" in r for r in v[1])) / 1e6
res = {"sans": [], "avec": []}
try:
    for mode in res: open(p, "w").write(src); d = build(mode); print(f"{mode} : premier build {d['s']:.1f} s, {d['G']:.0f} G, {d['Mo']:.0f} Mo écrits ; place {place(cible(mode))[0]:.0f} Mo", flush=True)
    for x in range(o.n + 1):
        q = o.quoi if o.quoi != "mélange" else ("constante", "ligne", "grandit")[x % 3]
        k0 = k
        for mode in res if x % 2 else reversed(res):
            k = k0; modifie(q); d = build(mode)
            if x: res[mode].append(d)
    for mode, v in res.items(): print(f"{mode:5}" + "  ".join(f"{q} {min(x[q] for x in v):.2f} (méd. {st.median(x[q] for x in v):.2f})" for q in ("s", "cpu", "G", "Mo", "disque")) + f"  corrigés {sum(x['corriges'] for x in v)}, reliés {sum(x['relies'] for x in v)}")
    for mode in res: t, e = place(cible(mode)); print(f"{mode} : place {t:.0f} Mo, dont {e:.0f} Mo que seul l'état garde (anciennes entrées)")
finally:
    open(p, "w").write(src)
    if not o.garde: [shutil.rmtree(cible(m), ignore_errors=True) for m in res]
