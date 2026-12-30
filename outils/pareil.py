#!/usr/bin/env python3
"""pareil.py <chaîne> [-j fils...] [-p projet] [-c crate] [-n 2] : la même commande rustc donne-t-elle deux fois les mêmes octets ?
Les dépendances se compilent une fois ; la crate visée est ensuite compilée n fois par nombre de fils, sans produire de code (-Zno-codegen)."""
import argparse, concurrent.futures as cf, glob, hashlib, json, os, shutil, subprocess, sys
R = os.path.dirname(os.path.abspath(__file__))
if len(sys.argv) > 2 and sys.argv[1] == "--enrobe":  # appelé par Cargo à la place de rustc
    a = sys.argv[2:]
    if "--crate-name" not in a or a[a.index("--crate-name") + 1] != os.environ["PAREIL_CRATE"] or "--test" in a or "--print" in a: os.execv(a[0], a)
    def un(j, k):
        o = f"{os.environ['PAREIL']}/{j}-{k}"; os.makedirs(o); b = list(a); b[b.index("--out-dir") + 1] = o
        for i, x in enumerate(b):
            if x.startswith("incremental="): del b[i-1:i+1]; break
        r = subprocess.run([*os.environ.get("PAREIL_PERF", "").split(), *b, "-Zunstable-options", *(["-Zno-codegen"] if not os.environ.get("PAREIL_CODE") else ["-Cincremental=" + o + "/inc"]), *([f"--jobs-frontend={j}"] if not os.environ.get("PAREIL_AIDES") else []), *os.environ.get("PAREIL_PLUS", "").split()], capture_output=True, text=True, env={**os.environ, "RUSTC_BOOTSTRAP": "1", **({"RUSTC_JOBS_FRONTEND": j} if os.environ.get("PAREIL_AIDES") else {})})
        if os.environ.get("PAREIL_PLUS"): open(o + "/dit", "w").write(r.stdout + r.stderr)
        if r.returncode: return f"ÉCHEC {r.stderr[-600:]}"
        return hashlib.md5(open(glob.glob(o + "/*.rmeta")[0], "rb").read()).hexdigest()[:12]
    for j in os.environ["PAREIL_FILS"].split(","):
        with cf.ThreadPoolExecutor(2) as e: h = list(e.map(lambda k: un(j, k), range(int(os.environ["PAREIL_N"]))))
        print(f"PAREIL {j} fils : {'identiques' if len(set(h)) == 1 else 'DIFFÉRENTS'}  {' '.join(h)}", file=sys.stderr, flush=True)
    sys.exit(1)  # le but est atteint : inutile de finir le build
a = argparse.ArgumentParser(); a.add_argument("chaine"); a.add_argument("-j", nargs="*", default=["8", "1"]); a.add_argument("-p", default="fleet"); a.add_argument("-c", default="grosse_crate"); a.add_argument("-n", default="2"); a.add_argument("--garde", action="store_true")
o = a.parse_args(); P = json.load(open(R + "/projets.json"))[o.p]; T = f"{R}/target/pareil-{o.chaine}"; D = f"{T}/sorties"; shutil.rmtree(D, ignore_errors=True); os.makedirs(D)
env = {**os.environ, "RUSTC": f"{R}/tc/{o.chaine}/bin/rustc", "RUSTC_WRAPPER": T + "/enrobe", "CARGO_TARGET_DIR": T, "CARGO_NET_OFFLINE": "true", "CARGO_BUILD_JOBS": "8", "RUSTFLAGS": "-Clinker-features=-lld",
       "PAREIL": D, "PAREIL_CRATE": o.c, "PAREIL_FILS": ",".join(o.j), "PAREIL_N": o.n}
open(T + "/enrobe", "w").write(f'#!/bin/sh\nexec python3 {R}/pareil.py --enrobe "$@"\n'); os.chmod(T + "/enrobe", 0o755)
r = subprocess.run([f"{R}/tc/1.100.1/bin/cargo", "build", "--lib"], cwd=f"{R}/bench/{P['dir']}", env=env, capture_output=True, text=True)
l = [x[7:] for x in r.stderr.splitlines() if x.startswith("PAREIL")]; print("\n".join(f"{o.chaine} {x}" for x in l) or "ÉCHEC\n" + r.stderr[-1500:])
if not o.garde: shutil.rmtree(D, ignore_errors=True)
sys.exit(not l or any("DIFF" in x or "ÉCHEC" in x for x in l))
