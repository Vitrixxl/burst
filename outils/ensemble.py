#!/usr/bin/env python3
"""ensemble.py <projet> <chaînes,…> [-j N] [-r passages] : à froid puis après trois modifications, chaînes alternées, sorties en mémoire si elles tiennent. Temps, CPU, instructions de tout le build."""
import argparse, json, os, re, shutil, signal, statistics, subprocess, sys
signal.signal(signal.SIGTERM, lambda *_: sys.exit(1))  # le fichier modifié est toujours remis
R = os.path.expanduser("~/.cache/rustc-rapide"); a = argparse.ArgumentParser(); a.add_argument("projet"); a.add_argument("tc"); a.add_argument("-j", type=int, default=8); a.add_argument("-r", type=int, default=1); a.add_argument("-q", default="build"); a.add_argument("-m", type=int, default=3, help="modifications mesurées, après une première pour chauffer"); o = a.parse_args()
P = json.load(open(R + "/projets.json"))[o.projet]; S = f"{R}/bench/{P['dir']}"; f = S + "/" + P["edit"]; orig = open(f).read(); base = re.sub(r"\n    std::hint::black_box\(\d+u64\); // banc", "", orig)
m = re.search(r"\n(?:pub(?:\([a-z]+\))? )?(?:async )?fn [^\n;]*\{\n", base); e0 = {k: v for k, v in os.environ.items() if not k.startswith(("CARGO", "RUST"))}; n = 100
def go(t, T):
    e = {**e0, "RUSTC": f"{R}/tc/{t}/bin/rustc", "RUSTC_WRAPPER": "", "CARGO_BUILD_RUSTC_WRAPPER": "", "CARGO_MAGASIN": "0", "CARGO_SEMIS": "0", "CARGO_NET_OFFLINE": "true", "CARGO_TARGET_DIR": T}
    os.sync()  # les écritures de la mesure d'avant ne comptent pas dans celle-ci
    q = subprocess.run(["nice", "-n", "39", R + "/compte", f"{R}/tc/{t}/bin/cargo", *o.q.split(), "--offline", "-j", str(o.j), *P.get("args", [])], cwd=S, env=e, capture_output=True, text=True, errors="replace"); assert q.returncode == 0, q.stderr[-1500:]
    return list(map(float, re.findall(r"[\d.]+", next(l for l in (q.stdout + q.stderr).splitlines() if "COMPTE" in l))))[:3]
F, M = {}, {}
try:
    for _ in range(o.r):
        for t in o.tc.split(","):
            T = f"{R}/target/ens-{o.projet}-{t}"; shutil.rmtree(T, ignore_errors=True); open(f, "w").write(base); F.setdefault(t, []).append(go(t, T))
        for _ in range(o.m + 1):
            for t in o.tc.split(","): n += 1; open(f, "w").write(base[:m.end()-1] + f"\n    std::hint::black_box({n}u64); // banc" + base[m.end()-1:]); M.setdefault(t, []).append(go(t, f"{R}/target/ens-{o.projet}-{t}"))
finally:
    open(f, "w").write(orig)
    for t in o.tc.split(","): shutil.rmtree(f"{R}/target/ens-{o.projet}-{t}", ignore_errors=True)
for t in o.tc.split(","):
    x = [statistics.median(c) for c in zip(*F[t])]; y = [statistics.median(c) for c in zip(*M[t][1:])]
    print(f"{o.projet} {o.q} {t:8} à froid {x[0]:7.1f} G {x[1]:6.1f} s CPU {x[2]:6.1f} s | modification {y[0]:6.2f} G {y[1]:5.2f} s CPU {y[2]:5.2f} s")
    if os.environ.get("BRUT"): print("   froid " + " ".join(f"{c[1]:.1f}" for c in F[t]) + " s ; modifications " + " ".join(f"{c[1]:.1f}" for c in M[t]) + " s", flush=True)
