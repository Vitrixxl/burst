#!/usr/bin/env python3
"""reel.py <chaîne> <projet:fichier[:fichier…]> [-n N] [--types VLFP] [--verifie] : ce que gagne la coupure sur un vrai espace de travail.

Types de modification, dans le premier corps de fonction ordinaire après le milieu du fichier (`--ou`) : V une valeur change ; L une ligne de plus ; F une fermeture de plus ;
P une fonction publique de plus en fin de fichier. Chaque mesure : temps, CPU total, RAM de pointe, crates recompilées, sans puis avec la coupure.
--verifie : recompile de force les crates sautées et compare leurs fichiers objets."""
import argparse, glob, hashlib, json, os, re, sys
ICI = os.path.dirname(os.path.abspath(__file__)); R = os.path.dirname(os.path.dirname(ICI))
sys.path.insert(0, R); sys.argv, args = ["bench"], sys.argv[1:]
exec(open(R + "/bench.py").read().rsplit("main()", 1)[0].replace("os.path.dirname(os.path.abspath(__file__))", repr(R)))
a = argparse.ArgumentParser(); a.add_argument("chaine"); a.add_argument("projet"); a.add_argument("-n", type=int, default=3); a.add_argument("--types", default="VLFP")
a.add_argument("--verifie", action="store_true"); a.add_argument("--ou", type=float, default=0.5); a.add_argument("--sous", default="build"); a.add_argument("--args", default="")
o = a.parse_args(args); projet, *fichiers = o.projet.split(":"); D = f"{B}/{projet}"; T = f"{R}/tc/{o.chaine}/bin"; CIBLE = f"{R}/target/reel-{o.chaine}/{projet}"
ENV = {k: v for k, v in os.environ.items() if not k.startswith(("CARGO", "RUST"))}
ENV.update(CARGO_BUILD_RUSTC_WRAPPER="", RUSTC=f"{T}/rustc", CARGO_NET_OFFLINE="true", CARGO_TERM_COLOR="never", RUSTFLAGS="-Clinker-features=-lld", CARGO_TARGET_DIR=CIBLE)
CMD = [f"{T}/cargo", o.sous, "-v", *o.args.split()]; LOG = f"{R}/logs/reel-{o.chaine}-{projet}.log"
ORDINAIRE = re.compile(r"\n(?:pub(?:\([a-z]+\))? )?fn \w+\([^{;]*\{\n")
def corps(s):
    """la première fonction ordinaire après le point `--ou` du fichier, sinon la première tout court"""
    ms = list(ORDINAIRE.finditer(s))
    for m in [m for m in ms if m.start() >= o.ou * len(s)] + ms:
        if "impl " not in m.group() and "#[inline" not in s[max(0, m.start() - 80):m.start()]: return m.end()
    raise SystemExit("pas de fonction ordinaire")
def modifie(f, orig, typ, i):
    p = corps(orig)
    ajout = {"V": f"    std::hint::black_box({1000 + i}u64);\n", "L": "    std::hint::black_box(1u64);\n" * i,
             "F": "    std::hint::black_box((|x: u64| x + 1)(1));\n" * i, "P": ""}[typ]
    fin = "".join(f"\npub fn ajoutee_{k}() -> u64 {{\n    {k}\n}}\n" for k in range(i)) if typ == "P" else ""
    open(f, "w").write(orig[:p] + ajout + orig[p:] + fin)
def build(saute):
    open(LOG, "w").close(); r = run_(CMD, D, {**ENV, **({} if saute else {"CARGO_SPARE_UNITS": "0"})}, LOG)
    faites = []  # les bibliothèques recompilées, puis combien de cibles d'un autre genre (exécutables : édition de liens)
    for l in open(LOG).read().splitlines():
        if l.lstrip().startswith("Running `") and "--crate-name " in l:
            n = re.search(r"--crate-name (\S+)", l).group(1); faites.append(n if "--crate-type lib" in l and "--test" not in l else "+")
    return r, tuple(PIC), sorted(x for x in faites if x != "+") + ["+"] * faites.count("+")
def objets():
    res = {}
    for f in glob.glob(CIBLE + "/debug/build/*/*/out/lib*.rlib"):
        b = open(f, "rb").read(); i = 8; h = {}
        while i < len(b):
            n, t = b[i:i+16], int(b[i+48:i+58]); c = b[i+60:i+60+t]; i += 60 + t + t % 2
            if c[:4] == b"\x7fELF" and not n.startswith(b"lib.rmeta"): h[hashlib.md5(c).hexdigest()] = n
        res[f] = set(h)
    return res
print(f"chaîne {o.chaine}, {projet}, cargo {o.sous} ; charge {os.getloadavg()[0]:.1f}", flush=True); build(True)
for f in fichiers:
    ch = f"{D}/{f}"; orig = open(ch).read()
    try:
        for typ in o.types:
            res = {}
            for saute in (False, True):
                modifie(ch, orig, typ, 1); build(saute); mes = []
                for i in range(2, o.n + 2):
                    modifie(ch, orig, typ, i + (10 if saute else 0)); mes.append(build(saute))
                res[saute] = min(mes, key=lambda m: m[0][0]), sorted(m[0][0] for m in mes)
                if saute and o.verifie:
                    faites = set(mes[-1][2]); avant = objets(); locales = {os.path.basename(os.path.dirname(c)): os.path.dirname(c) for c in glob.glob(D + "/**/Cargo.toml", recursive=True)}
                    noms = {re.search(r'name *= *"(.+?)"', open(c + "/Cargo.toml").read()).group(1): c for c in locales.values() if "[package]" in open(c + "/Cargo.toml").read()}
                    libs = {n: c for n, c in noms.items() if n.replace("-", "_") not in faites and os.path.exists(c + "/src/lib.rs") and any(f"/build/{n}/" in k for k in avant)}
                    for n, c in libs.items(): os.utime(c + "/src/lib.rs")
                    _, _, refaites = build(True); apres = objets()
                    dif = [n for n in libs if any(avant[k] != apres.get(k) for k in avant if f"/build/{n}/" in k)]
                    print(f"   vérifié : {len(libs)} crates sautées puis refaites ({' '.join(sorted(libs))}), objets différents : {dif or 'aucun'}; non refaites : {sorted({n.replace("-", "_") for n in libs} - set(refaites)) or 'aucune'}")
            (x, lx), (y, ly) = res[False], res[True]
            for nom, (m, l) in (("sans", res[False]), ("avec", res[True])):
                print(f"{f:34} {typ} {nom} {m[0][0]:6.2f} s  cpu {m[0][1]:6.1f} s  ram {m[1][0]:5d} Mo  {len(m[2]) - m[2].count('+')} bibliothèques, {m[2].count('+')} exécutables : {' '.join(x for x in m[2] if x != '+')[:90]}   {l}", flush=True)
    finally: open(ch, "w").write(orig)
