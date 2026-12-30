#!/usr/bin/env python3
"""ensemble.py <projet> <chaîne> <N> [0] : N dossiers du même projet construits en même temps, magasin vide (ou sans magasin avec « 0 »). Temps et CPU de l'ensemble, et combien de fois chaque crate a été compilée."""
import collections, os, re, resource, shutil, subprocess, sys, time
R = os.path.expanduser("~/.cache/rustc-rapide"); p, c, n = sys.argv[1], sys.argv[2], int(sys.argv[3]); sans = sys.argv[4:] == ["0"]; T = f"{R}/target/ensemble-{p}"; C = f"{R}/tc/{c}"; shutil.rmtree(T, ignore_errors=True); os.makedirs(T)
for i in range(n): subprocess.run(["cp", "-a", "--reflink=auto", f"{R}/bench/{p}", f"{T}/w{i}"], check=True); shutil.rmtree(f"{T}/w{i}/target", ignore_errors=True)
env = {k: v for k, v in os.environ.items() if not k.startswith(("CARGO_", "RUST"))} | dict(CARGO_NET_OFFLINE="true", RUSTC=C + "/bin/rustc", CARGO_BUILD_RUSTC_WRAPPER="", CARGO_MAGASIN="0" if sans else T + "/magasin", CARGO_TERM_COLOR="never")
r0 = resource.getrusage(resource.RUSAGE_CHILDREN); t = time.monotonic(); qs = [subprocess.Popen([C + "/bin/cargo", "build", "-v"], cwd=f"{T}/w{i}", env=env, stdout=subprocess.DEVNULL, stderr=open(f"{T}/j{i}", "w")) for i in range(n)]; fins = []
while len(fins) < n:
    for i, q in enumerate(qs):
        if q.poll() is not None and i not in [f[0] for f in fins]: fins.append((i, round(time.monotonic() - t, 1), q.returncode))
    time.sleep(0.05)
r = resource.getrusage(resource.RUSAGE_CHILDREN); compte = collections.Counter(x for i in range(n) for x in re.findall(r"Running `.*?--crate-name (\w+) .*?extra-filename=-(\w+)|Running `.*?--crate-name (build_script_build)\b.*?metadata=(\w+)", open(f"{T}/j{i}").read())); fois = collections.Counter(compte.values())
print(f"{n} {p} ensemble, {'sans magasin' if sans else 'magasin vide'} : {max(f[1] for f in fins)} s, cpu {r.ru_utime + r.ru_stime - r0.ru_utime - r0.ru_stime:.0f} s ; codes {[f[2] for f in fins]} ; unités compilées 1 fois : {fois[1]}, 2 à {n - 1} fois : {sum(v for k, v in fois.items() if 1 < k < n)}, {n} fois : {fois[n]}")
for i, q in enumerate(qs):
    if q.returncode: print(open(f"{T}/j{i}").read()[-1500:])
shutil.rmtree(T, ignore_errors=True)
