#!/usr/bin/env python3
"""positions.py <chaîne> <graine> <tours> [debug] : une crate tirée au hasard où chaque fonction panique (macros, fermetures, génériques, #[track_caller], include!, éléments imbriqués…), modifiée à chaque tour
(lignes ajoutées ou enlevées, éléments déplacés), compilée en -O avec le cache des unités et avec les vraies lignes données à LLVM (RUSTC_MODULE_CACHE_PLAIN=1). Les deux programmes doivent dire les mêmes fichiers, lignes et colonnes : messages de
panique, piles d'appels complètes (fonctions intégrées comprises), DW_AT_decl_line. Et le programme fait avec le cache doit être, à l'octet près, celui d'un cache vide."""
import collections, glob, hashlib, os, random, re, shutil, subprocess, sys
P = os.environ.get("PARTAGE") or os.path.expanduser("~/.cache/rustc-partage"); tc, graine, tours, *r = sys.argv[1:]; debug = r[0] if r else "1"; R = random.Random(int(graine)); B = f"{P}/tc/{tc}/bin"; S = f"{P}/target/positions-{tc}-{graine}-{os.environ.get('PANNE', '')[:3]}{debug.strip(chr(34))}"; D = S + "/src-crate"
DUMP = os.path.expanduser("~/.cache/rustc-rapide/llvm-ci/bin/llvm-dwarfdump")
shutil.rmtree(S, ignore_errors=True); os.makedirs(D + "/src"); os.makedirs(D + "/outils/src")
open(D + "/Cargo.toml", "w").write(f'[package]\nname = "pos"\nversion = "0.1.0"\nedition = "2021"\n[dependencies]\noutils = {{ path = "outils" }}\n[workspace]\nmembers = ["outils"]\n[profile.release]\ndebug = {debug}\ncodegen-units = 16\n')
open(D + "/outils/Cargo.toml", "w").write('[package]\nname = "outils"\nversion = "0.1.0"\nedition = "2021"\n')
MACROS = """#[macro_export]
macro_rules! casse { ($e:expr) => { if $e > 3 {
        panic!("casse {}", $e)
    } }; }
#[macro_export]
macro_rules! fonction { ($n:ident, $e:expr) => { #[inline(never)] pub fn $n(x: u64) -> u64 { let v: Option<u64> = if x > 1 { None } else { Some(x) };
        v.unwrap() + $e } }; }
#[macro_export]
macro_rules! deux { ($a:ident, $b:ident) => { pub fn $a(x: u64) -> u64 { let t = [1u64, 2]; t[x as usize] }
    pub fn $b(x: u64) -> u64 {
        10 / (x - x) } }; }
"""
def outils(k): return "\n" * k + MACROS + f"""
pub fn generique<T: std::fmt::Debug>(x: Option<T>, n: u64) -> u64 {{
    let r: Result<u64, Option<T>> = if n > 1 {{ Err(x) }} else {{ Ok(n) }};
    r.unwrap()
}}
#[inline]
pub fn integree(x: u64) -> u64 {{
    assert!(x < 2, "integree {{x}}");
    x
}}
#[track_caller]
pub fn suivie(x: u64) -> u64 {{ if x > 1 {{ panic!("suivie") }} x }}
"""
n = 0
def element():
    """(texte, appels)"""
    global n; n += 1; i = n; v = "\n" * R.randint(0, 2); attr = R.choice(["", "#[inline(never)]\n", "#[inline]\n", "/// Une\n/// doc.\n#[inline(never)]\n", "#[cold]\n"])
    return R.choice([
        lambda: (f"{attr}pub fn f{i}(x: u64) -> u64 {{\n{v}    let v: Option<u64> = if x > 1 {{ None }} else {{ Some(x) }};\n    v.unwrap()\n}}", [f"f{i}(5)"]),
        lambda: (f"{attr}pub fn f{i}(x: u64) -> u64 {{\n    if x == 3 {{\n{v}        panic!(\"f{i}\")\n    }}\n    let t = [1u64, 2, x];{v}\n    t[(x + 7) as usize]\n}}", [f"f{i}(3)", f"f{i}(4)"]),
        lambda: (f"{attr}pub fn f{i}(x: u64) -> u64 {{\n    outils::casse!(x);{v}\n    outils::casse!(\n        x + 3);\n    x\n}}", [f"f{i}(9)", f"f{i}(1)"]),
        lambda: (f"outils::fonction!(f{i},\n    {i});", [f"f{i}(6)"]),
        lambda: (f"outils::deux!(f{i}, g{i});", [f"f{i}(6)", f"g{i}(6)"]),
        lambda: (f"pub struct S{i}(pub u64);\nimpl S{i} {{\n{v}    pub fn a(&self) -> u64 {{ self.0.checked_sub(9).expect(\"a{i}\") }}\n\n    #[track_caller]\n    pub fn b(&self) -> u64 {{\n        if self.0 > 1 {{ panic!(\"b{i}\") }}\n        1\n    }}\n    pub fn c(&self) -> u64 {{\n        self.b()\n    }}\n}}", [f"S{i}(2).a()", f"S{i}(2).b()", f"S{i}(2).c()"]),
        lambda: (f"{attr}pub fn f{i}<T: std::fmt::Debug>(t: T, x: u64) -> u64 {{\n    let c = |y: u64| {{\n{v}        let r: Result<u64, &T> = if y > 1 {{ Err(&t) }} else {{ Ok(y) }};\n        r.unwrap()\n    }};\n    fn dedans{i}(x: u64) -> u64 {{\n        assert_eq!(x, 1);\n        x\n    }}\n    if x == 8 {{ dedans{i}(x) }} else {{ c(x) }}\n}}", [f"f{i}(1u8, 8)", f"f{i}(\"é\", 7)", f"f{i}(vec![2u16], 7)"]),
        lambda: (f"pub trait T{i} {{\n    fn t{i}(&self, x: u64) -> u64 {{\n{v}        outils::suivie(x)\n    }}\n    fn u{i}(&self, x: u64) -> u64;\n}}\nimpl T{i} for u8 {{\n    fn u{i}(&self, x: u64) -> u64 {{ outils::integree(x) + outils::generique(Some(*self), x) }}\n}}", [f"T{i}::t{i}(&1u8, 4)", f"T{i}::u{i}(&1u8, 4)"]),
        lambda: (f"pub mod m{i} {{\n    use super::*;\n{v}    pub const LOIN: &std::panic::Location<'static> = std::panic::Location::caller();\n    pub static ICI: u32 = line!();\n    pub fn f(x: u64) -> u64 {{\n        println!(\"{{LOIN}} {{ICI}} {{}} {{}}\", line!(), std::panic::Location::caller());\n        outils::generique(Some([x]), x)\n    }}\n}}", [f"m{i}::f(3)"]),
        lambda: (f"{attr}pub fn f{i}(x: u64) -> u64 {{\n    let f: fn(u64) -> u64 = outils::suivie;\n    let v: Vec<u64> = (0..x).map(|y| {{\n{v}        if y == 6 {{ std::hint::black_box(f)(y) }} else {{ y.pow(2) }}\n    }}).collect();\n" + "".join(f"    // {j}\n" for j in range(R.choice([0, 0, 0, 300, 2100]))) + f"    v[x as usize]\n}}", [f"f{i}(3)", f"f{i}(9)"]),
    ])()
fichiers = {f: [element() for _ in range(R.randint(9, 16))] for f in ("lib", "un", "deux", "inclus")}; vides = collections.defaultdict(int); decal = 0
def ecrit():
    for f, l in fichiers.items():
        t = "" if f != "lib" else "#![allow(unused, arithmetic_overflow, unconditional_panic)]\npub mod un;\npub mod deux;\npub mod inclus { include!(\"dans.inc\"); }\n"
        open(f"{D}/src/{'dans.inc' if f == 'inclus' else f + '.rs'}", "w").write(t + "".join("\n" * (1 + vides[id(x)]) + x[0] + "\n" for x in l))
    ap = [("" if f == "lib" else f + "::", a) for f, l in fichiers.items() for x in l for a in x[1]]; q = lambda p, a: "pos::" + p + re.sub(r"\b(T\d+)::", r"\1::", a)
    m = "use pos::*;\nfn main() {\n    std::panic::set_hook(Box::new(|i| println!(\"{i}\\n{}\", std::backtrace::Backtrace::force_capture())));\n" + "".join(f"    println!(\"--- {j}\"); let _ = std::panic::catch_unwind(|| {q(p, a)});\n" for j, (p, a) in enumerate(ap)) + "}\n"
    open(D + "/src/main.rs", "w").write(m); open(D + "/outils/src/lib.rs", "w").write(outils(decal)); return len(ap)
env = {k: v for k, v in os.environ.items() if not k.startswith(("CARGO", "RUST"))}; env.update(RUSTC=B + "/rustc", CARGO_BUILD_RUSTC_WRAPPER="", CARGO_TARGET_DIR=S + "/t", RUSTFLAGS="-Clinker-features=-lld --cap-lints=allow -Aunconditional_panic -Aarithmetic_overflow " + os.environ.get("FLAGS", ""), CARGO_MAGASIN="0", CARGO_SEMIS="0", CARGO_TERM_COLOR="never", CARGO_BUILD_JOBS="2", RUSTC_MODULE_CACHE_LOG=S + "/journal")
env["CARGO_RELEASE_GRAPH"] = "0"
if os.environ.get("GRAPHE"): env.update(RUSTC_RELEASE_GRAPH="1", CARGO_RELEASE_GRAPH="1")
if os.environ.get("PANNE"): env["RUSTC_MODULE_CACHE_FAIL"] = os.environ["PANNE"]  # ces unités font semblant de ne pas pouvoir être corrigées
def fait(**e):
    open(S + "/journal", "w").close(); subprocess.run(["find", D, "-name", "*.rs", "-exec", "touch", "{}", "+"]); r = subprocess.run(["nice", "-n", "19", B + "/cargo", "build", "--release", "-q"], cwd=D, env={**env, **e}, capture_output=True, text=True)
    if r.returncode: sys.exit("ÉCHEC " + r.stderr[-3000:])
    x = S + "/t/release/pos"; s = subprocess.run([x], capture_output=True, text=True, timeout=100); return hashlib.md5(open(x, "rb").read()).hexdigest(), noms(x, s.stdout) + f"\ncode {s.returncode} {s.stderr[-300:]}", lignes(x), collections.Counter(tuple(l.split("\t")[:2]) for l in open(S + "/journal"))
def noms(x, s):
    """Sans infos de debug, une pile donne un nom au hasard parmi ceux des fonctions identiques que LLVM a réunies : toujours le premier par ordre alphabétique."""
    if debug != "0": return s
    a = collections.defaultdict(list); [a[l.split(" ", 2)[0]].append(l.split(" ", 2)[2]) for l in subprocess.run(["nm", "-C", x], capture_output=True, text=True).stdout.splitlines() if l[0] != " "]
    m = {n: min(l) for l in a.values() for n in l}; return "\n".join(re.sub(r"^( +\d+: )(.*)$", lambda y: y[1] + m.get(y[2], y[2]), l) for l in s.split("\n"))
def lignes(x):
    if debug == "0": return []
    s = subprocess.run([DUMP, "--debug-info", x], capture_output=True, text=True).stdout; nom = ""; r = []
    for l in s.splitlines():
        if "DW_AT_name" in l or "DW_AT_linkage_name" in l: nom = l.split("(", 1)[1]
        elif re.search(r"DW_AT_(decl|call)_(line|file)", l) and "/rustc/" not in nom: r.append(nom + l.strip())
    return sorted(r)
def caches(depuis, vers): [os.rename(d, d.replace(depuis, vers)) for d in glob.glob(S + f"/t/release/**/{depuis}*", recursive=True) if os.path.basename(d).startswith(depuis)]
mal = echanges = 0; garde = []
for t in range(int(tours) + 1):
    if t:
        for _ in range(R.randint(1, 3)):
            f = R.choice(list(fichiers)); l = fichiers[f]; a = R.random(); x = R.choice(l)
            if a < .45: vides[id(x)] = R.choice([0, 1, 2, 5, 40])
            elif a < .6: l.remove(x); l.insert(R.randrange(len(l) + 1), x)
            elif a < .75: l.insert(R.randrange(len(l) + 1), element())
            elif a < .85 and len(l) > 5: l.remove(x)
            elif a < (1 if os.environ.get("GRAPHE") else .95) and re.search(r"\{\n", x[0]) and re.search(r"= (?=\w)", x[0]):  # une fin de ligne et un espace échangés : mêmes octets, autres lignes
                z = list(x[0]); i = R.choice([m.end() - 1 for m in re.finditer(r"\{\n", x[0])]); j = R.choice([m.end() - 1 for m in re.finditer(r"= (?=\w)", x[0])]); z[i], z[j] = z[j], z[i]; y = ("".join(z), x[1]); vides[id(y)] = vides[id(x)]; l[l.index(x)] = y; garde.append(x); echanges += 1
            else: decal = R.randint(0, 4)
    appels = ecrit(); a = fait(); caches("modules-", "ecarte-"); jette = lambda: subprocess.run(f"find {S}/t -name 'modules-*' -prune -exec rm -r {{}} +", shell=True); v = fait(); jette(); s = fait(RUSTC_MODULE_CACHE_PLAIN="1"); jette(); caches("ecarte-", "modules-")
    e = [n for n, x in (("octets", a[0] != v[0]), ("messages et piles", a[1] != s[1]), ("lignes de debug", a[2] != s[2])) if x]; mal += bool(e); c = a[3]
    print(f"tour {t}: {appels} appels, {a[1].count('panicked at')} paniques, {len(re.findall(r'^ +at ', a[1], re.M))} lignes de pile, {len(a[2])} attributs ; détours {sum(k[0] == 'lines' for k in c.elements())}, par le graphe {c['graph', 'found']}, repris {c['optimized', 'found']}/{c['optimized', 'found'] + c['optimized', 'made']}, vide {v[3]['optimized', 'found']}, sans {s[3]['optimized', 'found']} ; {'ÉCART ' + ', '.join(e) if e else 'pareil'}", flush=True)
    if e:
        for q, x in (("avec", a), ("sans", s)): open(f"{S}/{q}-{t}.txt", "w").write(x[1] + "\n" + "\n".join(x[2]))
print(mal, "écarts,", echanges, "échanges"); sys.exit(bool(mal))
