#!/usr/bin/env python3
"""valide.py <motifs.py|enveloppes.py|calculs.py> <n> <graine> [options de l'essai] : les programmes tirés au hasard sont-ils acceptés par l'officiel ? Rien n'est exécuté."""
import concurrent.futures as cf, os, subprocess, sys, tempfile
f, n, g, *x = sys.argv[1:]; R = os.path.expanduser("~/.cache/rustc-rapide"); sys.argv = [f, "1.100.1", *x]; s = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), f)).read(); s = s.split("MODES = ")[0].split("\ndef un(g)")[0]; G = {}; exec(s, G); d = tempfile.mkdtemp(prefix="valide-")
def un(k):
    open(f"{d}/{k}.rs", "w").write(G["programme"](k)); q = subprocess.run(["nice", "-n", "19", f"{R}/tc/1.100.1/bin/rustc", "--edition=2024", "-Awarnings", "-Aarithmetic_overflow", "-Aunconditional_panic", "--emit=metadata", "-o", f"{d}/{k}.rmeta", f"{d}/{k}.rs"], capture_output=True, text=True, env={**os.environ, "RUSTC_BOOTSTRAP": "1"}); return k, q.returncode, "\n".join(l for l in q.stderr.splitlines())[:700]
with cf.ThreadPoolExecutor(4) as t: L = list(t.map(un, range(int(g), int(g) + int(n))))
M = [l for l in L if l[1]]; print(f, x, f": {len(M)} refusés sur {len(L)}"); [print(m[0], m[2]) for m in M[:2]]
import shutil; shutil.rmtree(d)
