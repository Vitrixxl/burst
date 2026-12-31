#!/usr/bin/env python3
"""mutations.py <référence> <chaîne> <dossier de .rs> [-n essais] [-j 4] [-g graine] : des programmes abîmés au hasard (mut, &, move, clone, durées de vie, bornes, lignes…).
Les deux chaînes doivent dire exactement la même chose. La seconde tourne deux fois : avec RUSTC_CHECK_SHORTCUTS=1, où chaque raccourci est comparé au calcul complet et compté, et sans."""
import argparse, concurrent.futures as cf, collections, os, random, re, subprocess, sys, tempfile
a = argparse.ArgumentParser(); a.add_argument("ref"); a.add_argument("tc"); a.add_argument("src", nargs="+"); a.add_argument("-n", type=int, default=2000); a.add_argument("-j", type=int, default=4); a.add_argument("-g", type=int, default=1)
a.add_argument("--tels", action="store_true", help="les sources telles quelles, une fois chacune"); a.add_argument("--journal", default="/tmp/mutations.tsv"); a.add_argument("--garde", default="/tmp/mutations-ecarts"); o = a.parse_args(); os.makedirs(o.garde, exist_ok=True)
F = []
for d, _, fs in (x for s in o.src for x in os.walk(s)):
    if "/auxiliary" in d: continue
    for f in fs:
        if not f.endswith(".rs"): continue
        p = os.path.join(d, f)
        try: s = open(p).read()
        except (OSError, UnicodeDecodeError): continue
        if len(s) < 20000 and not re.search(r"//@ *(aux|proc-macro|needs|only|ignore|edition|.*compile-flags|rustc-env|revisions|run-rustfix)|extern crate|no_core|^mod \w+;|include", s, re.M): F.append(p)
F.sort(); assert F, "aucun source"; o.n = len(F) if o.tels else o.n
def hasard(r, s, motif, par):
    m = list(re.finditer(motif, s))
    if not m: return s
    m = r.choice(m); return s[:m.start()] + (par(m) if callable(par) else par) + s[m.end():]
def ligne(r, s, quoi):
    L = s.split("\n"); K = [i for i, l in enumerate(L) if l.strip().endswith(";") and not l.lstrip().startswith(("use ", "//", "type ", "#"))]
    if not K: return s
    i = r.choice(K)
    if quoi == "double": L.insert(i, L[i])
    elif quoi == "ote": del L[i]
    else: j = r.choice(K); L[i], L[j] = L[j], L[i]
    return "\n".join(L)
VIES = ["'a", "'b", "'static", "'_"]
M = {
    "ôte mut": lambda r, s: hasard(r, s, r"\bmut ", ""), "&mut en &": lambda r, s: hasard(r, s, r"&mut ", "&"), "& en &mut": lambda r, s: hasard(r, s, r"&(?=[a-z(\[])(?!mut)", "&mut "),
    "ôte &": lambda r, s: hasard(r, s, r"(?<=[ (,=])&(?=\w)", ""), "ôte clone": lambda r, s: hasard(r, s, r"\.(clone|to_string|to_owned|copied|cloned)\(\)", ""), "ôte move": lambda r, s: hasard(r, s, r"\bmove ", ""),
    "autre vie": lambda r, s: hasard(r, s, r"'(a|b|c|static|_)\b", lambda m: r.choice(VIES)), "ôte vie": lambda r, s: hasard(r, s, r"&'\w+ ", "&"), "ôte borne": lambda r, s: hasard(r, s, r"(?<=\w): [A-Z]\w*(<[^<>{}]*>)?(?=[,>+ ])", ""),
    "ôte + borne": lambda r, s: hasard(r, s, r" \+ ('\w+|[A-Z]\w*)", ""), "ôte 'a: 'b": lambda r, s: hasard(r, s, r"'\w+: '\w+", "'a"), "double ligne": lambda r, s: ligne(r, s, "double"), "ôte ligne": lambda r, s: ligne(r, s, "ote"),
    "échange lignes": lambda r, s: ligne(r, s, "echange"), "autre entier": lambda r, s: hasard(r, s, r"\b(u8|u16|u32|u64|usize|i32|i64|isize|f64|char|bool)\b", lambda m: r.choice(["u8", "u32", "usize", "i64", "f64", "bool", "String", "&str"])),
    "ôte *": lambda r, s: hasard(r, s, r"(?<=[ (,=])\*(?=\w)", ""), "ôte dyn": lambda r, s: hasard(r, s, r"\bdyn ", "impl "), "Box en Rc": lambda r, s: hasard(r, s, r"\bBox\b", lambda m: r.choice(["std::rc::Rc", "Vec", "Option", "std::cell::RefCell"])),
    "autre opérateur": lambda r, s: hasard(r, s, r" (\+|-|\*|/|%|&|\||\^|<<|>>|==|!=|<|>|<=|>=) ", lambda m: " " + r.choice("+ - * / % & | ^ << >> == != < > <= >=".split()) + " "), "autre nombre": lambda r, s: hasard(r, s, r"\b\d+\b", lambda m: r.choice(["1.5", "true", "'c'", "-1", "300", "0u8", "\"x\""])),
    "ôte ?Sized": lambda r, s: hasard(r, s, r"\?Sized", lambda m: r.choice(["Sized", "Copy", "Clone"])), "ôte derive": lambda r, s: hasard(r, s, r"#\[derive\([^)]*\)\]", ""), "ôte type": lambda r, s: hasard(r, s, r"(?<=let )(\w+): [^=;]+(?= =)", lambda m: m[1]),
}
def lance(tc, f, d, env):
    e = {k: v for k, v in os.environ.items() if not k.startswith("RUSTC")} | {"RUST_BACKTRACE": "0", "RUSTC_BOOTSTRAP": "1", **env}
    try: q = subprocess.run([f"{tc}/bin/rustc", "--edition", "2021", "--crate-type", "lib", "--emit=metadata", "-o", d + "/x.rmeta", f], capture_output=True, text=True, errors="replace", timeout=60, cwd=d, env=e); return q.returncode, re.sub(r"built on [\d-]+|long-type-\d+", "…", q.stderr.replace(d, ""))  # la date du compilateur, un nom tiré de son numéro
    except subprocess.TimeoutExpired: return -1, "TROP LONG"
def un(k):
    r = random.Random(f"{o.g}-{k}"); noms = []; voulu = r.choice([1, 1, 1, 2, 3])
    if o.tels: p = F[k]; s = open(p).read()
    while not noms and not o.tels:  # jusqu'à un programme vraiment modifié
        p = r.choice(F); s = open(p).read()
        for _ in range(12):
            n = r.choice(list(M)); t = M[n](r, s)
            if t != s: noms.append(n); s = t
            if len(noms) == voulu: break
    with tempfile.TemporaryDirectory() as d:
        f = d + "/x.rs"; open(f, "w").write(s); a = lance(o.ref, f, d, {}); b = lance(o.tc, f, d, {"RUSTC_CHECK_SHORTCUTS": "1", "RUSTC_CHECK_SHORTCUTS_LOG": d + "/j"})
        b = lance(o.tc, f, d, {}) if a == b else b  # sans contrôle aussi : le calcul complet peut donner lui-même l'erreur que le raccourci oublie
        j = open(d + "/j").read() if os.path.exists(d + "/j") else ""; open(o.journal, "a").write(j)
    codes = re.findall(r"^error\[(E\d+)\]", a[1], re.M); loin = "SCCs" in j; genre = "juste" if a[0] == 0 else "faux : " + (codes[0] if codes else "durée de vie" if "lifetime may not live" in a[1] else "autre")
    if "internal compiler error" in a[1] or "unexpectedly panicked" in a[1] or a[1] == "TROP LONG": return "la référence plante", None, loin
    if a == b: return genre, None, loin
    g = f"{o.garde}/{o.g}-{k}.rs"; open(g, "w").write(s); open(g + ".ref", "w").write(a[1]); open(g + ".nous", "w").write(b[1]); return "ÉCART", f"{g} ({os.path.basename(p)}, {', '.join(noms)})", loin
C = collections.Counter(); L = collections.Counter()
with cf.ThreadPoolExecutor(o.j) as x:
    for genre, e, loin in x.map(un, range(o.n)):
        C[genre] += 1; L["faux" if genre.startswith("faux") else genre] += loin
        if e: print("ÉCART", e, flush=True)
faux = sum(v for g, v in C.items() if g.startswith("faux")); print(f"{o.n} programmes de {len(F)} sources : {C['juste']} encore justes, {faux} faux dont {L['faux']} jusqu'aux emprunts, {C['la référence plante']} où la référence plante, {C['ÉCART']} écarts")
print("  " + ", ".join(f"{g[7:]} {v}" for g, v in C.most_common(40) if g.startswith("faux")))
sys.exit(C["ÉCART"] > 0)
