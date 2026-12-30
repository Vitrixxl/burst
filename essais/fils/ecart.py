#!/usr/bin/env python3
"""ecart.py <chaîne> <fichier de tests/ui> [fois] : compile n fois avec 4 fils, et montre seulement ce qui change dans les messages par rapport à un fil"""
import sys, subprocess, os, re, difflib, tempfile, collections, concurrent.futures as cf
R = os.path.expanduser("~/.cache/rustc-rapide"); c, f, n = sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 30
src = f"{R}/src/rustc-1.100.1-src/tests/ui/{f}"; t = open(src).read(); e = re.search(r"^//@ ?edition: ?(\d+)", t, re.M); d = [f"--edition={e[1]}"] if e else []
for m in re.finditer(r"^//@ ?compile-flags: ?(.*)$", t, re.M): d += m[1].split()
def un(j):
    with tempfile.TemporaryDirectory(prefix="ecart-") as w:
        q = subprocess.run([f"{R}/tc/{c}/bin/rustc", src, "--crate-name=essai", "--out-dir=" + w, "--crate-type=lib", *d, f"-Cincremental={w}/inc"], cwd=w, env={**os.environ, "RUSTC_BOOTSTRAP": "1", "RUSTC_JOBS_FRONTEND": j, "RUSTC_ICE": "0"}, capture_output=True, text=True)
    return f"code {q.returncode}\n" + re.sub(r"thread 'rustc' \(\d+\)", "thread", q.stderr)
A = un("1"); D = collections.Counter()
with cf.ThreadPoolExecutor(10) as x:
    for b in x.map(lambda _: un("4"), range(n)):
        if b != A: D["\n".join(l[:200] for l in difflib.unified_diff(A.splitlines(), b.splitlines(), "1 fil", "4 fils", lineterm="", n=1))[:1500]] += 1
print(f, ":", sum(D.values()), "différents sur", n)
for k, v in D.most_common(2): print(f"--- {v} fois\n{k}")
