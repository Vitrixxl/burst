#!/usr/bin/env python3
"""incr.py <chaîne[:réglage]> [-n N] [-g graine] [-j N] : des programmes de blocs2 compilés en incrémental, puis modifiés trois fois dans le même dossier (des fonctions changent, d'autres non) ; chaque état comparé à l'officiel sans incrémental."""
import argparse, concurrent.futures as cf, os, random, re, shutil, subprocess, sys, tempfile, importlib.util
a = argparse.ArgumentParser(); a.add_argument("v"); a.add_argument("-n", type=int, default=6); a.add_argument("-g", type=int, default=1); a.add_argument("-j", type=int, default=6); o = a.parse_args(); R = os.path.expanduser("~/.cache/rustc-rapide")
sys.argv = ["blocs2.py", "-n", "0", "x"]; sp = importlib.util.spec_from_file_location("b2", os.path.dirname(os.path.abspath(__file__)) + "/blocs2.py"); b2 = importlib.util.module_from_spec(sp); sys.stdout, vrai = open(os.devnull, "w"), sys.stdout; sp.loader.exec_module(b2); sys.stdout = vrai; b2.o.f = 24
def lance(t, d, x, src, inc):
    out = f"{d}/m-{t}"; q = subprocess.run([f"{R}/tc/{t}/bin/rustc", "--edition=2024", "-Cdebug-assertions=on", "-Aarithmetic_overflow", "-Aunconditional_panic", "-Clinker-features=-lld", "-Cdebuginfo=1", "--crate-name", "m", *([f"-Cincremental={d}/inc"] if inc else []), "-o", out, src], env={**os.environ, "RELECTURE": x, "RUSTC_WRAPPER": "", "RUSTC_LOG": ""}, capture_output=True, text=True, errors="replace")
    if q.returncode: return f"rustc {q.returncode} {q.stderr[-400:]}"
    if inc and "cranelift" not in subprocess.run(["readelf", "-p", ".comment", out], capture_output=True, text=True).stdout.lower(): return "pas le moteur attendu"
    try: q = subprocess.run([out], capture_output=True, text=True, timeout=60, errors="replace")
    except subprocess.TimeoutExpired: return "ne finit pas"
    return q.stdout + (f"code {q.returncode}" if q.returncode else "")
def un(g):
    d = tempfile.mkdtemp(prefix="incr-"); t, _, x = o.v.partition(":"); r = random.Random(g); e = []
    base = b2.programme(g).split("\n"); autre = b2.programme(g + 500000).split("\n"); idx = [i for i, l in enumerate(base) if l.startswith("#[inline(never)] fn g")]
    corps = lambda P, k: next(i for i, l in enumerate(P) if l.startswith(f"#[inline(never)] fn g{k}("))
    for tour in range(4):
        if tour:
            for k in r.sample(range(b2.o.f), 4): i, j = corps(base, k), corps(autre, k); base[i:i + 3], autre[j:j + 3] = autre[j:j + 3], base[i:i + 3]
        s = f"{d}/m.rs"; open(s, "w").write("\n".join(base)); A, B = lance("1.100.1", d, "", s, False), lance(t, d, x, s, True)
        if A.startswith("rustc") or A == "ne finit pas": continue
        if A != B: e.append(f"graine {g} tour {tour} : " + next((f"{p[:80]} | {q[:160]}" for p, q in zip(A.splitlines(), B.splitlines() + [""] * 99) if p != q), "?"))
    shutil.rmtree(d); return e
with cf.ThreadPoolExecutor(o.j) as x: E = [l for e in x.map(un, range(o.g * 1000, o.g * 1000 + o.n)) for l in e]
print("\n".join(E[:5])); print(f"{o.v} : {o.n} programmes × 4 états, {len(E)} écarts")
