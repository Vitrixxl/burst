#!/usr/bin/env python3
"""micro.py prend <chaîne> <projet> [build|check]   : compile le projet et note chaque appel à rustc
micro.py joue <capture> <s de CPU> <n> <config>...   : rejoue un échantillon, une crate à la fois, configs alternées
Une config : <chaîne>[@VAR=valeur…] ; chaîne = tc/<chaîne>/bin/rustc. Donne le temps, le CPU, la RAM (max de VmHWM anonyme+fichiers) et les défauts de page."""
import json, os, shutil, subprocess, sys, time
R = os.path.expanduser("~/.cache/rustc-rapide"); D = R + "/target/micro"
PROJ = {"hub": "hub", "fleet": "fleet", "apps": "distribution/apps", "natif": "natif"}
CHAMPS = ("mur", "cpu", "sys", "instr", "cycles", "itlb", "l1i", "rss", "fautes")
def une(argv, env, cwd):
    o = f"{D}/compte-{os.getpid()}.json"; p = subprocess.run([R + "/final/compte", o, *argv], env=env, cwd=cwd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    if p.returncode: sys.exit(f"ÉCHEC {argv[:6]}\n{p.stderr.decode()[-1500:]}")
    d = json.load(open(o)); return [d[k] for k in CHAMPS]
if sys.argv[1] == "note":  # appelé par cargo à la place de rustc
    vrai, rest = os.environ["MICRO_VRAI"], sys.argv[2:]; a = time.monotonic(); r = subprocess.run([vrai, *rest], close_fds=False)
    if r.returncode == 0 and "--crate-name" in rest and "___" not in rest:
        with open(os.environ["MICRO_NOTES"], "a") as f:
            f.write(json.dumps(dict(args=rest, cwd=os.getcwd(), env=dict(os.environ), s=time.monotonic() - a)) + "\n")
    sys.exit(r.returncode)
if sys.argv[1] == "prend":
    tc, p = sys.argv[2:4]; mode = (sys.argv[4:] or ["build"])[0]; cap = f"{D}/{tc}-{p}-{mode}"; shutil.rmtree(cap, ignore_errors=True); os.makedirs(cap)
    w = cap + "/rustc"; open(w, "w").write(f"#!/bin/sh\nexec python3 {os.path.abspath(__file__)} note \"$@\"\n"); os.chmod(w, 0o755)
    env = {**os.environ, "RUSTC": w, "MICRO_VRAI": f"{R}/tc/{tc}/bin/rustc", "MICRO_NOTES": cap + "/notes.jsonl", "CARGO_BUILD_RUSTC_WRAPPER": "", "CARGO_NET_OFFLINE": "true",
           "CARGO_TARGET_DIR": cap + "/t", "RUSTFLAGS": "-Clinker-features=-lld", **dict(x.split("=", 1) for x in sys.argv[5:])}
    subprocess.run([f"{R}/tc/{tc}/bin/cargo", mode, "-q"], cwd=f"{R}/bench/{PROJ[p]}", env=env, check=True); print(cap, sum(1 for _ in open(cap + "/notes.jsonl")), "appels")
else:
    cap, cible, n = f"{D}/{sys.argv[2]}", float(sys.argv[3]), int(sys.argv[4]); cfgs = sys.argv[5:]
    U = [json.loads(l) for l in open(cap + "/notes.jsonl")]
    U = [u for u in U if not any(x in ("bin", "proc-macro") for x in u["args"]) and "build_script_build" not in u["args"]]; U.sort(key=lambda u: -u["s"])
    # une crate sur k, de la plus longue à la plus courte, pour la durée voulue
    k = max(1, round(sum(u["s"] for u in U) / cible)); E = U[k // 2::k]
    out = cap + "/sortie"; res = {c: [[] for _ in E] for c in cfgs}
    def joue(c, u):
        tc, *v = c.split("@"); a = list(u["args"]); i = a.index("--out-dir"); shutil.rmtree(out, ignore_errors=True); os.makedirs(out); a[i + 1] = out
        a = [x for x in a if not x.startswith("incremental=")]; a = [x for j, x in enumerate(a) if not (x == "-C" and (j + 1 == len(a) or a[j + 1].startswith("-") or a[j + 1] in ("-C",)))]
        env = {k: w for k, w in u["env"].items() if not k.startswith("MICRO_") and k != "CARGO_MAKEFLAGS"}; env.update(x.split("=", 1) for x in v)
        return une([f"{R}/tc/{tc}/bin/rustc", *a], env, u["cwd"])
    for r in range(n):
        for i, u in enumerate(E):
            for c in (cfgs if (r + i) % 2 == 0 else cfgs[::-1]): res[c][i].append(joue(c, u))
    print(f"{len(E)} crates, {n} passes ; le minimum de chaque mesure, en somme (RAM : la plus grosse, et la moyenne)"); ref = None
    print(f"{'':52}" + "".join(f"{x:>17}" for x in ("mur s", "cpu s", "sys s", "Ginstr", "Gcycles", "iTLB M", "L1i M", "RAM max", "RAM moy", "défauts k")))
    for c in cfgs:
        m = [[min(x[j] for x in l) for l in res[c]] for j in range(len(CHAMPS))]; t = [sum(m[0]), sum(m[1]), sum(m[2]), sum(m[3]) / 1e9, sum(m[4]) / 1e9, sum(m[5]) / 1e6, sum(m[6]) / 1e6, max(m[7]), sum(m[7]) / len(E), sum(m[8]) / 1e3]
        ref = ref or t; print(f"{c:52}" + "".join(f"{x:9.2f}{100*(x/(y or 1)-1):+6.1f} %" if c != cfgs[0] else f"{x:9.2f}        " for x, y in zip(t, ref)))
