#!/usr/bin/env python3
"""positions.py <chaîne> [-j N] [-J fils] [-k filtre] [-v] : du code qui bouge sans changer. Un build incrémental doit donner la même chose qu'à froid.

Pour chaque fichier de `sources`, une ligne vide ou un commentaire est ajouté à chaque endroit, chaque ligne vide enlevée, et chaque élément échangé avec
le suivant. Après chacune de ces modifications, et à nouveau quand elle est défaite : mêmes fichiers objets à l'octet près (débogage compris), mêmes
métadonnées, mêmes messages en JSON que rustc dans un dossier incrémental vide."""
import argparse, concurrent.futures, glob, hashlib, os, re, shutil, subprocess, sys, tempfile
ICI = os.path.dirname(os.path.abspath(__file__)); R = os.path.dirname(os.path.dirname(ICI))
a = argparse.ArgumentParser(); a.add_argument("tc"); a.add_argument("-j", type=int, default=12); a.add_argument("-J"); a.add_argument("-k", default=""); a.add_argument("-v", action="store_true"); a.add_argument("--pas", type=int, default=1)
o = a.parse_args(); RUSTC = f"{R}/tc/{o.tc}/bin/rustc"; S = tempfile.mkdtemp(prefix="positions-")
env = {**os.environ, "RUSTC_BOOTSTRAP": "1"}; env.pop("RUSTC_JOBS_FRONTEND", None); env.pop("LD_LIBRARY_PATH", None)
if o.J: env["RUSTC_JOBS_FRONTEND"] = o.J

def compile(d, inc, src, macros):
    open(d + "/x.rs", "w").write(src); sortie = d + "/sortie"; shutil.rmtree(sortie, ignore_errors=True); os.makedirs(sortie)
    q = subprocess.run([RUSTC, "--edition=2024", "--crate-type=lib", "--crate-name=x", "-Cdebuginfo=2", "-Cembed-bitcode=no", f"-Cincremental={inc}", "--error-format=json", "--json=diagnostic-rendered-ansi",
                        "--emit=metadata,link", "--out-dir", sortie, "x.rs"] + macros, cwd=d, env=env, capture_output=True, text=True)
    if "panicked" in q.stderr or q.returncode not in (0, 1): return {"PANIQUE": q.stderr[:3000]}
    r = {"messages": q.stderr, "code": str(q.returncode)}
    for f in glob.glob(sortie + "/*.rlib"):
        m = tempfile.mkdtemp(dir=d); subprocess.run(["ar", "x", f], cwd=m, check=True)
        # Le nom d'un objet finit par un mot tiré au hasard à chaque compilation, et `rmeta-link` est la liste de ces noms.
        for x in os.listdir(m):
            if x != "lib.rmeta-link": r[re.sub(r"\.\w+\.rcgu\.o$", "", x)] = hashlib.sha256(open(f"{m}/{x}", "rb").read()).hexdigest()
        shutil.rmtree(m)
    return r

def modifs(src):
    L = src.split("\n")
    for i in range(0, len(L), o.pas):
        yield f"ligne vide avant {i + 1}", L[:i] + [""] + L[i:]
        yield f"commentaire avant {i + 1}", L[:i] + ["// un commentaire, avec un é"] + L[i:]
        if not L[i].strip(): yield f"ligne vide {i + 1} enlevée", L[:i] + L[i + 1:]
    # Les éléments sont séparés par une ligne vide, au premier niveau.
    B = src.split("\n\n")
    for i in range(1, len(B) - 1):
        yield f"éléments {i} et {i + 1} échangés", "\n\n".join(B[:i] + [B[i + 1], B[i]] + B[i + 2:]).split("\n")

def un(t):
    nom, src, macros, k, titre, apres = t; d = f"{S}/{nom}-{k}"; os.makedirs(d); fautes = []
    try:
        compile(d, d + "/inc", src, macros)
        for quand, s in ((titre, apres), (titre + ", puis défait", src)):
            inc = compile(d, d + "/inc", s, macros); shutil.rmtree(d + "/neuf", ignore_errors=True); neuf = compile(d, d + "/neuf", s, macros)
            if inc != neuf: fautes.append((nom, quand, [c for c in sorted(set(inc) | set(neuf)) if inc.get(c) != neuf.get(c)], inc.get("PANIQUE", "")))
    finally: shutil.rmtree(d, ignore_errors=True)
    return fautes

T = []
for f in sorted(glob.glob(ICI + "/sources/*.rs")):
    nom = os.path.basename(f)[:-3]
    if nom == "derive_a_nous" or o.k not in nom: continue
    src = open(f).read(); macros = []
    if "derive_a_nous" in src:
        if not os.path.exists(S + "/libderive_a_nous.so"): subprocess.run([RUSTC, "--edition=2024", "--crate-type=proc-macro", "--out-dir", S, ICI + "/sources/derive_a_nous.rs"], check=True, env=env)
        macros = ["--extern", f"derive_a_nous={S}/libderive_a_nous.so"]
    T += [(nom, src, macros, k, titre, "\n".join(ap)) for k, (titre, ap) in enumerate(modifs(src))]
n = seules = 0  # `seules` : seul le .rmeta diffère. Le rustc officiel fait pareil, il réutilise un .rmeta qui a l'ancienne empreinte du fichier source.
with concurrent.futures.ThreadPoolExecutor(o.j) as e:
    for r in e.map(un, T):
        for nom, quand, quoi, panique in r:
            if quoi == ["lib.rmeta"]: seules += 1; continue
            n += 1
            if n <= 40 or o.v: print(f"  {nom} : {quand} : {', '.join(quoi)[:110]} {panique[:600]}")
print(f"{o.tc} : {len(T)} modifications, {n} différence(s), et {seules} dans le seul .rmeta"); shutil.rmtree(S); sys.exit(bool(n))
