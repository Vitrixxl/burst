#!/usr/bin/env python3
"""trace.py <chaîne> <projet> <sortie.json> [-j n] : build à froid avec --timings et --unit-graph ; graphe des unités avec début, .rmeta, fin, CPU et phases de rustc"""
import json, os, re, shutil, subprocess, sys, time
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) if os.path.basename(os.path.dirname(os.path.abspath(__file__))) == "precoce" else os.path.dirname(os.path.abspath(__file__))
c, p, out = sys.argv[1:4]; j = sys.argv[sys.argv.index("-j") + 1:][:1] if "-j" in sys.argv else []; P = json.load(open(R + "/projets.json"))[p]; T = f"{R}/target/trace-{c}-{p}"; J = f"{R}/logs/trace-{c}-{p}.jl"; W = f"{R}/logs/trace-w-{c}-{p}.py"
tc = f"{R}/tc/{c}"; shutil.rmtree(T, ignore_errors=True); open(J, "w").close(); PHASES = "--phases" in sys.argv; SOUS = "check" if "--check" in sys.argv else "build"
open(W, "w").write(f'''#!/usr/bin/python3 -IS
import os, sys, time, json
a = sys.argv[1:]; t = time.time()
if "--crate-name" not in a or "-" in a: os.execvp(a[0], a)
r = w = None
if {PHASES}:
    os.environ["RUSTC_BOOTSTRAP"] = "1"; a += ["-Ztime-passes", "-Ztime-passes-format=json"]; r, w = os.pipe()
pid = os.fork()
if pid == 0:
    if w: os.dup2(w, 2); os.close(r); os.close(w)
    os.execvp(a[0], a)
ph = []; art = {{}}
if w:
    os.close(w)
    for l in os.fdopen(r, "r", errors="replace"):
        if l.startswith("time: "): d = json.loads(l[6:]); ph.append((d["pass"], d["time"], round(time.time() - t, 4))); continue
        if '"emit":"' in l: d = json.loads(l); art[d["emit"]] = round(time.time() - t, 4)
        sys.stderr.write(l); sys.stderr.flush()
_, st, u = os.wait4(pid, 0); g = lambda k: a[a.index(k) + 1]; ex = [x[7:].strip('"') for x in a if x.startswith("extra-filename=")]
open({J!r}, "a").write(json.dumps(dict(t=t, d=time.time() - t, cpu=u.ru_utime + u.ru_stime, ram=u.ru_maxrss // 1024, nom=g("--crate-name"), v=os.environ.get("CARGO_PKG_VERSION"), pkg=os.environ.get("CARGO_PKG_NAME"), test="--test" in a,
    type=[a[i + 1] for i in range(len(a)) if a[i] == "--crate-type"], fils=os.environ.get("RUSTC_JOBS_FRONTEND") or [x for x in a if "jobs" in x], ph=ph, art=art)) + "\\n"); sys.exit(os.waitstatus_to_exitcode(st) & 255)
'''); os.chmod(W, 0o755)
env = {**os.environ, "CARGO_NET_OFFLINE": "true", "CARGO_TARGET_DIR": T, "RUSTC": tc + "/bin/rustc", "RUSTFLAGS": "-Clinker-features=-lld", "CARGO_MAGASIN": "0", "CARGO_SEMIS": "0", "CARGO_BUILD_RUSTC_WRAPPER": W, "RUSTC_BOOTSTRAP": "0"}; env.pop("RUSTC_BOOTSTRAP")
os.path.exists(tc + "/lib/libgit2.so.1.9") and env.update(LD_LIBRARY_PATH=tc + "/lib"); d = f"{R}/bench/{P['dir']}"; cargo = tc + "/bin/cargo"; extra = ["-j", j[0]] if j else []
g = json.loads(subprocess.run([cargo, SOUS, "--unit-graph", "-Zunstable-options"], cwd=d, env={**env, "RUSTC_BOOTSTRAP": "1"}, capture_output=True, text=True, check=True).stdout)
t = time.time(); r = subprocess.run([cargo, SOUS, "--timings", *extra], cwd=d, env=env, capture_output=True, text=True); fin = time.time() - t; assert r.returncode == 0, r.stderr[-6000:]
h = open(f"{T}/cargo-timings/cargo-timing.html").read(); ud = json.loads(re.search(r"const UNIT_DATA = (\[.*?\]);\n", h, re.S)[1])
json.dump(dict(chaine=c, projet=p, fin=fin, t0=t, graphe=g, temps=ud, rustc=[json.loads(l) for l in open(J)]), open(out, "w")); shutil.rmtree(T, ignore_errors=True)
print(f"{c} {p} : {fin:.1f} s, {len(ud)} unités, {len(g['units'])} dans le graphe")
