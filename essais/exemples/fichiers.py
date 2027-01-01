#!/usr/bin/env python3
"""fichiers.py <chaîne> <dossiers…> [-j N] [--part i/n] : ce que rustc dit des exemples d'une crate (RUSTC_EXAMPLES), contre ce que le rustdoc officiel y trouve.
« none » : rustdoc ne doit en trouver aucun, ne rien dire d'autre et bien finir. « ignored » : il ne doit en trouver que des ignorés. Pas de fichier : rustdoc se lance, rien à vérifier ; on compte ceux où il n'y avait pourtant rien."""
import argparse, collections, concurrent.futures as cf, json, os, re, shutil, subprocess, sys, tempfile
R = os.path.expanduser("~/.cache/rustc-rapide"); a = argparse.ArgumentParser(); a.add_argument("tc"); a.add_argument("dossiers", nargs="+"); a.add_argument("-j", type=int, default=6); a.add_argument("--part", default="0/1"); a.add_argument("--ref", default="1.100.1"); a.add_argument("-v", action="store_true"); o = a.parse_args()
i, n = map(int, o.part.split("/")); F = sorted(os.path.join(d, f) for D in o.dossiers for d, _, fs in os.walk(os.path.abspath(D)) for f in fs if f.endswith(".rs") and "/auxiliary" not in d)[i::n]; S = tempfile.mkdtemp(prefix="ex-", dir="/dev/shm")
E = {k: v for k, v in os.environ.items() if not k.startswith(("CARGO", "RUST"))} | {"RUSTC_BOOTSTRAP": "1", "RUSTC_ICE": "0"}
NOTHING = "\nrunning 0 tests\n\ntest result: ok. 0 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.00s\n\n"
def un(x):
    k, f = x; s = open(f, errors="replace").read(); ed = re.search(r"//@\s*(?:\[\w+\]\s*)?edition:\s*(\d+)", s); ed = ed[1] if ed else "2024" if k % 3 == 0 else "2021"; d = f"{S}/{k}"; os.makedirs(d); m = f"{d}/m"
    c = ["--crate-name", "x", f"--edition={ed}", "--crate-type", "lib"]
    try: q = subprocess.run([f"{R}/tc/{o.tc}/bin/rustc", *c, f, "--emit=metadata", "--out-dir", d], capture_output=True, text=True, errors="replace", env=E | {"RUSTC_EXAMPLES": m}, timeout=60)
    except subprocess.TimeoutExpired: return f, "trop long", ""
    try:
        t = open(m).read() if os.path.exists(m) else ""
        if q.returncode: return f, "FICHIER MALGRÉ UNE ERREUR" if t else "ne compile pas", ""
        try: j = subprocess.run([f"{R}/tc/{o.ref}/bin/rustdoc", "--test", *c, f, "-Zunstable-options", "--output-format=doctest"], capture_output=True, text=True, errors="replace", env=E, timeout=60, cwd=d)
        except subprocess.TimeoutExpired: return f, "trop long", ""
        try: L = json.loads(j.stdout)["doctests"]
        except (ValueError, KeyError): L = None
        if not t: return f, "rustdoc, et il y a des exemples" if L else "rustdoc, pour rien" if L == [] else "rustdoc, qui échoue", ""
        if L is None: return f, "RUSTDOC ÉCHOUE", j.stderr[:300]
        if t == "none":
            if L: return f, "OUBLI", str([(x["file"], x["line"]) for x in L])[:200]
            v = subprocess.run([f"{R}/tc/{o.ref}/bin/rustdoc", "--test", *c, f], capture_output=True, text=True, errors="replace", env=E, timeout=60, cwd=d)
            if v.returncode or v.stderr: return f, "MESSAGE PERDU", f"{v.returncode} {v.stderr[:300]}"
            return f, "aucun, et c'est vrai" if v.stdout == NOTHING else "AUTRE TEXTE", "" if v.stdout == NOTHING else v.stdout[:300]
        if not re.fullmatch(r"ignored [0-9a-f]{32}", t): return f, "FICHIER INCONNU", t[:100]
        bad = [x for x in L if x["doctest_attributes"]["ignore"] != "All"]
        if bad or not L: return f, "PAS TOUS IGNORÉS", str([(x["line"], x["doctest_attributes"]["ignore"]) for x in bad])[:200]
        if j.stderr: return f, "MESSAGE PERDU", j.stderr[:300]
        return f, "ignorés, et c'est vrai", ""
    finally: shutil.rmtree(d, ignore_errors=True)
C = collections.Counter()
with cf.ThreadPoolExecutor(o.j) as x:
    for f, q, d in x.map(un, enumerate(F)):
        C[q] += 1
        if q.split(",")[0].isupper() or (o.v and q == "rustdoc, pour rien"): print(f"{q} {f} {d}", flush=True)
shutil.rmtree(S); print(f"{o.tc} {o.part} : {len(F)} fichiers ; " + ", ".join(f"{v} {k}" for k, v in C.most_common())); sys.exit(any(k.split(",")[0].isupper() for k in C))
