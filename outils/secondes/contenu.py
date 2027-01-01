"""contenu.py <chaîne> <projet> <crate> <taille d'unité> <commit A> <commit B> : ce que contient chaque unité d'une crate après l'import, aux deux commits, cache vide. Combien d'unités changent, et à cause de quoi : définitions changées, parues, disparues, déplacées."""
import collections, glob, json, os, re, shutil, subprocess, sys
H = os.path.expanduser("~/.cache/rustc-rapide"); tc, projet, crate, taille, *E = sys.argv[1:]; Q = H + "/secondes"; B = f"{Q}/tc/{tc}/bin"; S = f"{H}/target/contenu"; shutil.rmtree(S, True); os.makedirs(S + "/x"); C = json.load(open(Q + "/projets.json"))[projet]
subprocess.run(["git", "clone", "-q", f"{Q}/bench/{projet}", S + "/x/src-crate"], check=True); D = os.path.normpath(S + "/x/src-crate/" + C.get("sous", ".")); T = S + "/t"
for q in C.get("voisins", []): os.path.exists(f"{H}/bench/{q}") and os.symlink(os.path.realpath(f"{H}/bench/{q}"), f"{S}/x/{q}")
open(S + "/w", "w").write(f'#!/bin/bash\ncase " $* " in *" --crate-name {crate} "*) mkdir -p {S}/d; RUSTC_DUMP_UNITS={S}/d exec "$@";; esac; exec "$@"\n'); os.chmod(S + "/w", 0o755)
env = {k: v for k, v in os.environ.items() if not k.startswith(("CARGO", "RUST"))}
env.update(CARGO_HOME=Q + "/cargo-home", RUSTC=B + "/rustc", RUSTC_WRAPPER=S + "/w", CARGO_TARGET_DIR=T, RUSTFLAGS="-Clinker-features=-lld --cap-lints=allow", CARGO_MAGASIN="0", CARGO_SEMIS="0", CARGO_NET_OFFLINE="true", CARGO_BUILD_JOBS=os.environ.get("J", "6"), CARGO_PROFILE_RELEASE_LTO="false", RUSTC_LARGE_UNIT=taille, CARGO_TERM_COLOR="never")
conf = [y for c in os.environ.get("CONF", "").split(";") if c for y in ("--config", c)]
for n, e in zip("AB", E):
    subprocess.run(["git", "checkout", "-q", "--detach", "-f", e], cwd=D, check=True)
    r = subprocess.run(["nice", "-n", "19", B + "/cargo", "build", *C.get("commande", ["--release"]), *conf], cwd=D, env=env, capture_output=True, text=True)
    if r.returncode: sys.exit(r.stderr[-2000:])
    os.makedirs(f"{S}/{n}"); z = glob.glob(S + "/d/*.bc"); print(e, len(z), "unités", sorted({os.path.basename(f)[:40] for f in z})[:2], flush=True)
    for f in z: shutil.move(f, f"{S}/{n}/" + re.sub(r"^.*?-cgu\.", "", os.path.basename(f)).split(".")[0])
    subprocess.run(f"find {T} -name 'modules-*' -prune -exec rm -r {{}} +", shell=True)
net = lambda s: re.sub(r"(?<=[ (,{])(!|#)\d+\b", r"\1", s)
def lit(f):
    t = subprocess.run([H + "/llvm-ci/bin/llvm-dis", "-o", "-", f], capture_output=True, text=True, errors="replace").stdout; d = {}; cur = None
    for l in t.split("\n"):
        if cur: d[cur].append(l); cur = None if l == "}" else cur; continue
        m = re.match(r'(define|declare) .*?@("[^"]*"|[\w.$]+)\(', l)
        if m: d[m[2]] = [l]; cur = m[2] if m[1] == "define" else None; continue
        m = re.match(r'@("[^"]*"|[\w.$]+) = ', l)
        if m: d["@" + m[1]] = [l]
    return {k: net("\n".join(v)) for k, v in d.items()}
def cas(u):
    a, b = f"{S}/A/{u}", f"{S}/B/{u}"
    if open(a, "rb").read() == open(b, "rb").read(): return u, None
    x = lit(a), lit(b); return (u, "même texte") if x[0] == x[1] and list(x[0]) == list(x[1]) else (u, x)
A, Z = set(os.listdir(S + "/A")), set(os.listdir(S + "/B")); print("noms communs", len(A & Z), "seulement A", sorted(A - Z)[:5], "seulement B", sorted(Z - A)[:5]); mots = collections.Counter(); ex = {}
for u in sorted(A & Z):
    u, r = cas(u)
    if r is None or r == "même texte": print(f"{u:32} {r or 'pareille'}"); continue
    a, b = r; ch = [k for k in a if k in b and a[k] != b[k]]; pa, pb = [k for k in a if k not in b], [k for k in b if k not in a]; ordre = [k for k in a if k in b] == [k for k in b if k in a]; imp = sum("available_externally" in a[k].split("\n")[0] for k in ch)
    print(f"{u:32} {len(a)} → {len(b)} définitions ; changées {len(ch)} (importées {imp}), disparues {len(pa)}, parues {len(pb)}, ordre {'pareil' if ordre else 'CHANGÉ'}", flush=True)
    for k in ch[:400]:
        for x, y in zip(a[k].split("\n"), b[k].split("\n")):
            if x != y: mots[re.sub(r"[0-9a-f]{6,}|\d+", "N", x.strip())[:90]] += 1; ex.setdefault(u, (k[:100], x.strip()[:260], y.strip()[:260])); break
    for k in pa[:3]: print("      disparue", k[:150])
    for k in pb[:3]: print("      parue   ", k[:150])
    if u in ex: print("      ex.", *ex[u], sep="\n          ")
print("\n".join(f"{n:6} {q}" for q, n in mots.most_common(25)))
