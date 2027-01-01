#!/usr/bin/env python3
"""pointe.py <projet> <build|check>[-froid] <configs...> : au moment où la RAM propre est la plus haute après une modification, quels processus la prennent ?
Trois modifications par config ; la pointe médiane est détaillée. À froid : un seul passage."""
import json, os, re, subprocess, sys, threading, time, shutil
import signal; signal.signal(signal.SIGTERM, lambda *_: sys.exit(1))  # le fichier modifié est toujours remis
R = os.path.expanduser("~/.cache/rustc-rapide"); __file__ = R + "/bench.py"; exec(open(R + "/bench.py").read().rsplit("main()", 1)[0])
p, quoi, *cs = sys.argv[1:]; froid = quoi.endswith('-froid'); quoi = quoi.split('-')[0]; P = PROJ[p]; d = f"{B}/{P['dir']}"; f = f"{d}/{P['edit']}"
def photo(sid):
    r = []
    for q in os.listdir("/proc"):
        if not q.isdigit(): continue
        try:
            if int(open(f"/proc/{q}/stat").read().rsplit(")", 1)[1].split()[3]) != sid: continue
            a = int(re.search(r"RssAnon:\s+(\d+)", open(f"/proc/{q}/status").read())[1]) // 1024; c = open(f"/proc/{q}/cmdline").read().split("\0")
            n = os.path.basename(c[0]); n = "rustc " + c[c.index("--crate-name") + 1] if "--crate-name" in c else n
            if a: r.append((a, n))
        except (OSError, TypeError, IndexError): pass
    return sorted(r, reverse=True)
for c in cs:
    cfg = json.load(open(R + "/configs.json"))[c]; T = f"{R}/target/pointe-{c}"; env = {**os.environ, "CARGO_BUILD_RUSTC_WRAPPER": "", "CARGO_NET_OFFLINE": "true", "CARGO_TARGET_DIR": T, **{k: v.replace("$R", R) for k, v in cfg["env"].items()}}
    cargo = cfg["cargo"].replace("$R", R); run = lambda: subprocess.run([cargo, quoi], cwd=d, env=env, capture_output=True)
    try:
        v = []; shutil.rmtree(T, ignore_errors=True)
        if not froid: edit(f, 0); assert run().returncode == 0
        for i in range(1 if froid else 3):
            edit(f, None if froid else int(time.time() * 10) % 10**8); q = subprocess.Popen([cargo, quoi], cwd=d, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True); m = []; t = time.monotonic()
            while q.poll() is None:
                x = photo(q.pid)
                if sum(a for a, _ in x) > sum(a for a, _ in m): m = x; quand = time.monotonic() - t
                time.sleep(0.05 if froid else 0.01)
            v.append((sum(a for a, _ in m), round(quand, 2), round(time.monotonic() - t, 2), m))
        s, quand, dt, m = sorted(v)[len(v) // 2]; print(f"== {c} : pointe {[x[0] for x in sorted(v)]} Mo, à {quand} s sur {dt} s, {len(m)} processus\n   " + ", ".join(f"{n} {a}" for a, n in m[:14]) + f" ; rustc : {sum(n.startswith('rustc') for _, n in m)}, en tout {sum(a for a, n in m if n.startswith('rustc'))} Mo", flush=True)
    finally: edit(f, None); shutil.rmtree(T, ignore_errors=True)
