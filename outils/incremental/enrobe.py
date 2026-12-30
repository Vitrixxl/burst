#!/usr/bin/env python3
"""enrobe.py <rustc> <args...> : lance rustc ; pour la crate mesurée, compte instructions, CPU et RAM dans $MESURE."""
import os, sys, subprocess, time, re, threading, json
a = sys.argv[1:]
cible = os.environ.get("MESURE_CRATE", "grosse_crate")
if not os.environ.get("MESURE") or "--crate-name" not in a or a[a.index("--crate-name") + 1] != cible or "--test" in a:
    os.execv(a[0], a)
a += os.environ.get("MESURE_DRAPEAUX", "").split()
P = os.path.expanduser("~/.cache/rustc-rapide-inc/dl/perf/usr")
s = "/tmp/perf-%d.csv" % os.getpid()
env = dict(os.environ); vieux = env.get("LD_LIBRARY_PATH")
cmd = [P + "/bin/perf", "stat", "-x,", "-o", s, "-e", "instructions:u,cycles:u,task-clock,page-faults", "--", *a]
if os.environ.get("MESURE_PERF"):
    cmd = [P + "/bin/perf", "record", "-q", "-e", "cycles:u", "-F", "1500", "-o", os.environ["MESURE_PERF"], *(["--call-graph", "lbr"] if os.environ.get("MESURE_LBR") else []), "--", *a]
    env["LD_LIBRARY_PATH"] = P + "/lib" + (":" + vieux if vieux else ""); sys.exit(subprocess.run(cmd, env=env).returncode)
env["LD_LIBRARY_PATH"] = P + "/lib" + (":" + vieux if vieux else "")
env["LC_ALL"] = "C"
t = time.monotonic(); p = subprocess.Popen(cmd, env=env); anon = tot = 0; fin = threading.Event()
def enfants(pid):
    try: return [int(x) for x in open(f"/proc/{pid}/task/{pid}/children").read().split()]
    except OSError: return []
def sonde():
    global anon, tot
    while not fin.wait(0.04):
        for c in enfants(p.pid):
            try:
                x = open(f"/proc/{c}/status").read()
                anon = max(anon, int(re.search(r"RssAnon:\s+(\d+)", x).group(1)) + int(re.search(r"VmSwap:\s+(\d+)", x).group(1))); tot = max(tot, int(re.search(r"VmRSS:\s+(\d+)", x).group(1)))
            except (OSError, AttributeError): pass
th = threading.Thread(target=sonde); th.start(); c = p.wait(); dt = time.monotonic() - t; fin.set(); th.join()
r = dict(mur=round(dt, 2), anon=anon // 1024, rss=tot // 1024)
for l in open(s):
    f = l.split(",")
    if len(f) > 2 and f[0].replace(".", "").isdigit():
        n = f[2].strip("/u").split("/")[-1].split(":")[0]; v = float(f[0])
        if f[2].startswith("cpu_"): v *= float(f[4]) / 100  # cœurs de deux sortes : à additionner, sans l'extrapolation que perf fait pour chacune
        r[n] = round(r.get(n, 0) + v / 1e9, 2) if n in ("instructions", "cycles") else round(v / 1e3, 2) if n == "task-clock" else int(v)
os.unlink(s)
open(os.environ["MESURE"], "a").write(json.dumps(r) + "\n"); sys.exit(c if c >= 0 else 1)
