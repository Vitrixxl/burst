"""compare.py <chaîne> : le même programme -O -g, sans coupe et coupé au plus fin, suivi par gdb : mêmes arrêts, mêmes lignes, mêmes piles ; et toute valeur que les deux savent montrer doit être la même. « optimized out » d'un seul côté est compté, pas refusé."""
import collections, os, re, subprocess, sys
W = os.path.expanduser("~/.cache/rustc-rapide/tranches"); R = f"{W}/tc/{sys.argv[1]}/bin/rustc"; S = f"{W}/gdb/suivi.rs"; T = f"/tmp/suivi-{os.getpid()}"; os.makedirs(T); L = [i + 1 for i, l in enumerate(open(S)) if "// ici" in l and not l.startswith("//")]; mal = 0
MONTRE = ["class M(gdb.Command):", " def __init__(s): super().__init__('montre', gdb.COMMAND_DATA)", " def invoke(s, a, t):", "  try: v = str(gdb.parse_and_eval(a))", "  except gdb.error as e: v = 'ABSENTE ' + str(e)", "  print(a.split('::')[-1] + ' = ' + v)", "M()", "class P(gdb.Command):", " def __init__(s): super().__init__('pose', gdb.COMMAND_BREAKPOINTS)", " def invoke(s, a, t):", "  try: gdb.execute('break ' + a)", "  except gdb.error as e: print('PAS DE CODE ' + a); gdb.execute('tbreak main')", "P()"]
def gdb(x):
    c = ["set pagination off", "set confirm off", "set width 0", "set print frame-arguments all", "set breakpoint pending off", "python", *MONTRE, "end"]
    for l in L: c += [f"pose suivi.rs:{l}", "commands", "silent", 'printf "@@@\\n"', "bt 8", 'printf "@args\\n"', "info args", 'printf "@locales\\n"', "info locals", 'printf "@statiques\\n"', "montre suivi::COMPTE", "montre suivi::TABLE", "montre suivi::BRUTE", "up", 'printf "@appelant\\n"', "info locals", "continue", "end"]
    open(T + "/c", "w").write("\n".join(c + ["run", 'printf "@@@fin\\n"', "info functions suivi::", "quit"]) + "\n"); r = subprocess.run(["gdb", "-q", "-nx", "-batch", "-iex", "set auto-load off", "-x", T + "/c", x], capture_output=True, text=True, timeout=200, env={**os.environ, "DEBUGINFOD_URLS": ""}); return r.stdout, r.stderr
net = lambda s: re.sub(r"\.[0-9A-F]{6,16}\b", "", re.sub(r"0x[0-9a-f]+", "0x…", s))
for o in ("-O -Ccodegen-units=4", "-Copt-level=1 -Ccodegen-units=4", "-O -Ccodegen-units=16", "-O -Ccodegen-units=4 -Cforce-frame-pointers=yes", "-Copt-level=s -Ccodegen-units=4"):
    P = []
    for s in ("0", "1"):
        x = f"{T}/p{s}"; subprocess.run(["rm", "-rf", T + "/cache", T + "/j" + s]); r = subprocess.run([R, "--edition", "2021", "-g", *o.split(), "-Clinker-features=-lld", "-Clinker=" + os.path.expanduser("~/.cargo/cc-rapide"), S, "-o", x], capture_output=True, text=True, env={**os.environ, "RUSTC_MODULE_CACHE": T + "/cache", "RUSTC_SIZE_OF_PARTS": s, "RUSTC_MODULE_CACHE_LOG": T + "/j" + s}); assert not r.returncode, r.stderr[-900:]
        g, e = gdb(x); P.append(([b for b in net(g).split("@@@\n")[1:]], g, e)); open(f"{T}/g{s}", "w").write(g + "\n=====\n" + e)
    A, B = P[0][0], P[1][0]; coupes = sum(l.startswith("cut") for l in open(T + "/j1")); pile = val = seul = vus = 0; ex = []; quoi = collections.Counter()
    def champs(b): z = re.split(r"@(args|locales|statiques|appelant)\n", b); return z[0], dict(zip(z[1::2], z[2::2]))
    for i, (a, b) in enumerate(zip(A, B)):
        (pa, ca), (pb, cb) = champs(a), champs(b); f = lambda p: [re.sub(r"^#(\d+)\s+(0x…\s+in\s+)?", r"#\1 ", l) for l in p.split("\n") if l.startswith("#")]; sans = lambda l: re.sub(r"\(.*?\) at ", " at ", l)
        if list(map(sans, f(pa))) != list(map(sans, f(pb))): pile += 1; ex.append(("pile", i, f(pa)[:4], f(pb)[:4]))
        for k in ca:
            d = lambda t: {m[1]: m[2] for m in re.finditer(r"(?m)^(\$?\w+) = (.*)$", t)}; da, db = (list(d(c.get(k, "")).items()) for c in (ca, cb)); da, db = dict((re.sub(r"^\$\d+$", f"${j}", n), v) for j, (n, v) in enumerate(da)), dict((re.sub(r"^\$\d+$", f"${j}", n), v) for j, (n, v) in enumerate(db))
            for n in set(da) | set(db):
                u, v = da.get(n), db.get(n)
                if u is None or v is None or any(m in u + v and (m in u) != (m in v) for m in ("optimized out", "ABSENTE")): seul += 1; quoi[f"{n} ({k}) : {u and u[:40]} / {v and v[:40]}"] += 1
                else:
                    vus += 1
                    if u != v: val += 1; ex.append((k, i, n, u[:90], v[:90]))
    bien = len(A) == len(B) and len(A) > len(L) and not pile and not val and coupes; mal += not bien
    print(f"{o:52} {coupes} coupées ; arrêts {len(A)} et {len(B)}, piles différentes {pile}, valeurs comparées {vus}, différentes {val}, montrées d'un seul côté {seul} : {'bien' if bien else 'À VOIR'}"); [print("    ", *e) for e in ex[:6]]; [print("     d'un seul côté", n, "fois", q) for q, n in quoi.most_common(8)]
    if "Cannot" in P[1][2] and "Cannot" not in P[0][2]: print("     gdb se plaint :", P[1][2][:300])
subprocess.run(["rm", "-rf", T]) if not mal else print("gardé :", T); sys.exit(bool(mal))
