#!/usr/bin/env python3
"""mesure.py <projet> <tours> <rustc[@cargo][:VAR=val,…]> … [-j n] : builds à froid en alternance ; temps, CPU, instructions (tous les processus), RAM propre de pointe (100 fois par seconde). Le meilleur de chaque, et la dispersion."""
import json, os, re, shutil, subprocess, sys, threading, time
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); a = sys.argv[1:]; j = a[a.index("-j") + 1] if "-j" in a else None; quoi = "check" if "--check" in a else "build"
p, tours, *cs = [x for i, x in enumerate(a) if not x.startswith("-") and (i == 0 or a[i - 1] != "-j")]; P = json.load(open(R + "/projets.json"))[p]; H = os.sysconf("SC_PAGE_SIZE")
def anon(sid):
    t = 0
    for q in os.listdir("/proc"):
        if not q.isdigit(): continue
        try:
            if int(open(f"/proc/{q}/stat").read().rsplit(")", 1)[1].split()[3]) == sid: x = open(f"/proc/{q}/statm").read().split(); t += (int(x[1]) - int(x[2])) * H
        except (OSError, IndexError): pass
    return t >> 20
def autres():
    c = list(map(int, open("/proc/stat").readline().split()[1:9])); return (sum(c) - c[3] - c[4]) / os.sysconf("SC_CLK_TCK")
def un(c):
    n, _, e = c.partition(":"); n, _, cg = n.partition("@"); tc = f"{R}/tc/{n}"; cg = f"{R}/tc/{cg or n}/bin/cargo"; T = f"{R}/target/mesure-{p}"; shutil.rmtree(T, ignore_errors=True); log = f"{R}/logs/mesure.log"
    env = {**os.environ, "CARGO_TARGET_DIR": T, "RUSTC": tc + "/bin/rustc", "RUSTFLAGS": "-Clinker-features=-lld", "CARGO_MAGASIN": "0", "CARGO_SEMIS": "0", "CARGO_NET_OFFLINE": "true", "CARGO_BUILD_RUSTC_WRAPPER": "", **dict(x.split("=") for x in e.split(",") if x)}
    if n == "base" or os.path.exists(tc + "/lib/libgit2.so.1.9"): env["LD_LIBRARY_PATH"] = tc + "/lib"
    r0 = os.times(); o0 = autres(); t = time.monotonic(); f = open(log, "w"); q = subprocess.Popen([R + "/compte", cg, quoi, *(["-j", j] if j else [])], cwd=f"{R}/bench/{P['dir']}", env=env, stdout=f, stderr=f, start_new_session=True); pic = 0
    while q.poll() is None: pic = max(pic, anon(q.pid)); time.sleep(.01)
    dt = time.monotonic() - t; r1 = os.times(); cpu = r1.children_user + r1.children_system - r0.children_user - r0.children_system; o = max(0, autres() - o0 - cpu - (r1.user + r1.system - r0.user - r0.system)) / dt
    s = open(log).read(); assert q.returncode == 0, s[-1500:]; m = re.findall(r"COMPTE ([\d.]+)", s); return dt, cpu, float(m[-1]) if m else 0, pic, o
res = {c: [] for c in cs}
for t in range(int(tours)):
    for c in (cs if t % 2 == 0 else cs[::-1]): res[c].append(un(c))
shutil.rmtree(f"{R}/target/mesure-{p}", ignore_errors=True)
for c, l in res.items(): b = [min(x[i] for x in l) for i in range(4)]; print(f"{p} {quoi} {c:34} {b[0]:6.2f} s  CPU {b[1]:6.1f} s  {b[2]:6.1f} Gi  RAM {b[3]:5d} Mo   temps {[round(x[0], 1) for x in l]} RAM {[x[3] for x in l]} autres cœurs {[round(x[4], 1) for x in l]}")
