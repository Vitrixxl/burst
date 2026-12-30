#!/usr/bin/env python3
"""reel.py <chaîne> <projet> [build|test] : sur un vrai projet, les exécutables d'un worktree neuf semé contre ceux d'un build à froid fait au même endroit, dans un dépôt sans voisin (donc avec les mêmes noms d'unités, et le même magasin s'il y en a un) :
code et données (sections), puis fichier et ligne de 3 000 adresses prises au hasard, par addr2line. Ensuite la même chose après une modification. À la fin, aucun fichier ne doit citer le voisin."""
import hashlib, os, random, re, shutil, subprocess, sys
R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); H = os.path.expanduser("~")
c, p, quoi = sys.argv[1], sys.argv[2], (sys.argv[3:] or ["build"])[0]; ws = p; EDIT = {"hub": "crates/coeur/src/commandes.rs", "natif": "ui/src/timer.rs"}[p]
T = f"{R}/tc/{c}/bin"; base = f"{R}/bench-semis/{p}"; princ = base + "/principal"; d = base + "/reel"; w = f"{d}/{ws}"
ENV = {k: v for k, v in os.environ.items() if not k.startswith(("CARGO", "RUST", "GIT"))}
ENV.update(CARGO_HOME=R + "/target/cargo-home-registre", RUSTC=T + "/rustc", CARGO_NET_OFFLINE="true", CARGO_BUILD_JOBS=os.environ.get("J", "6"), CARGO_TERM_COLOR="never", CARGO_BUILD_RUSTC_WRAPPER=R + "/essai/semis/direct", CARGO_TARGET_X86_64_UNKNOWN_LINUX_GNU_LINKER=H + "/.cargo/cc-rapide")
CMD = {"build": ["build", "--workspace"], "test": ["test", "--no-run", "--workspace"]}[quoi]
def cargo(voisin=True):
    if not voisin: os.rename(d + "/.git", base + "/reel.git"); subprocess.run(["git", "init", "-q", d], check=True)
    try: r = subprocess.run([T + "/cargo", *CMD], cwd=w, env=ENV, capture_output=True, text=True); assert r.returncode == 0, r.stderr[-3000:]
    finally:
        if not voisin: shutil.rmtree(d + "/.git"); os.rename(base + "/reel.git", d + "/.git")
    return len(re.findall(r"^\s+Compiling", r.stderr, re.M))
def executables():
    res = []
    for x, ds, fs in os.walk(w + "/target/debug/build"):
        for f in fs:
            q = f"{x}/{f}"
            if os.access(q, os.X_OK) and "." not in f and open(q, "rb").read(4) == b"\x7fELF" and not re.match(r"build[_-]script", f): res.append(q)
    return sorted(res)
def sections(f):
    s = subprocess.run(["readelf", "-SW", f], capture_output=True, text=True).stdout; b = open(f, "rb").read(); h = {}
    for m in re.finditer(r"\] (\.\S+)\s+(\S+)\s+([0-9a-f]+) ([0-9a-f]+) ([0-9a-f]+)", s):
        if m[1] in (".text", ".rodata", ".data", ".data.rel.ro", ".tdata", ".init_array", ".eh_frame", ".rela.dyn"): h[m[1]] = hashlib.md5(b[int(m[4], 16):int(m[4], 16) + int(m[5], 16)]).hexdigest()[:10]
    return h
def lignes(f):
    a = [l.split() for l in subprocess.run(["nm", f], capture_output=True, text=True).stdout.splitlines()]; a = sorted({l[0] for l in a if len(l) == 3 and l[1] in "tT"}); random.Random(1).shuffle(a)
    return subprocess.run(["addr2line", "-e", f, "-f", "-i", *a[:3000]], capture_output=True, text=True).stdout
def etat(): return {f[len(w):]: (sections(f), lignes(f), hashlib.md5(open(f, "rb").read()).hexdigest()) for f in executables()}
def compare(etape, n, a, b, m):
    pb = [f"{f} : sections {[s for s in a[f][0] if a[f][0][s] != b[f][0].get(s)]}" for f in a if f in b and a[f][0] != b[f][0]] + [f"{f} : lignes : " + str([(x, y) for x, y in zip(a[f][1].splitlines(), b[f][1].splitlines()) if x != y][:3]) for f in a if f in b and a[f][1] != b[f][1]]
    if a.keys() != b.keys(): pb.append(f"pas les mêmes exécutables : {a.keys() ^ b.keys()}")
    print(f"{p} {quoi} {etape} : {n} crates recompilées, {m} à froid ; {len(a)} exécutables, {sum(len(x[1].splitlines()) for x in a.values())} lignes d'addr2line, {sum(x[1].count(w) for x in a.values())} dans le projet, {sum(a[f][2] == b[f][2] for f in a if f in b)} identiques à l'octet près : " + ("identiques" if not pb else "DIFFÉRENTS\n  " + "\n  ".join(pb)[:3000]), flush=True)
shutil.rmtree(d, ignore_errors=True); subprocess.run(["git", "worktree", "prune"], cwd=princ, check=True); subprocess.run(["git", "worktree", "add", "-q", "--detach", d], cwd=princ, check=True)
for etape in ("neuf", "modifié"):
    if etape == "modifié":
        f = f"{w}/{EDIT}"; s = open(f).read(); m = re.search(r"\n(?:pub(?:\([a-z]+\))? )?(?:async )?fn [^\n;]*\{\n", s); open(f, "w").write(s[:m.end()-1] + "\n    std::hint::black_box(77u64); // banc" + s[m.end()-1:])
    n = cargo(); a = etat()
    cite = [q for x, _, fs in os.walk(w + "/target") if "/incremental" not in x for q in (f"{x}/{f}" for f in fs) if princ.encode() in open(q, "rb").read()]
    if cite: print("citent le voisin :", len(cite), cite[:5])
    os.rename(w + "/target", w + "/target.semis"); m = cargo(False); b = etat(); compare(etape, n, a, b, m); shutil.rmtree(w + "/target"); os.rename(w + "/target.semis", w + "/target")
shutil.rmtree(d)
