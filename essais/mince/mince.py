#!/usr/bin/env python3
"""mince.py <chaîne> [cas…] : les bibliothèques minces (des liens vers les objets, pas une copie) dans tout ce qui lit, déplace ou efface une `.rlib`.
Chaque cas part d'un petit espace de travail neuf : `a` (bibliothèque), `b` (bibliothèque qui utilise a) et `p` (programme, essais, exemple de documentation)."""
import glob, hashlib, os, re, shutil, subprocess, sys, tempfile, traceback
R = os.path.expanduser("~/.cache/rustc-rapide"); c = sys.argv[1]; B = f"{R}/tc/{c}/bin"; CAS = []; rates = 0
def cas(f): CAS.append(f); return f
class P:
    def __init__(s, **e):
        s.d = tempfile.mkdtemp(prefix="mince-"); s.w = s.d + "/w"; s.e = e
        s.ecrit("Cargo.toml", '[workspace]\nmembers = ["a", "b", "p"]\nresolver = "3"\n')
        s.crate("a", "", "pub mod m { pub fn un() -> u32 { 1 } }\npub fn deux<T: std::fmt::Debug>(x: T) -> String { format!(\"{x:?}\") }\n#[inline(never)] pub fn a() -> u32 { m::un() + VALEUR }\npub const VALEUR: u32 = 10;\npub fn jamais() -> u32 { 77 }\n")
        s.crate("b", 'a = { path = "../a" }', "pub fn b() -> u32 { a::a() * 2 }\npub mod autre { pub fn o() -> String { a::deux(b\"x\") } }\n")
        s.crate("p", 'b = { path = "../b" }\na = { path = "../a" }', "/// ```\n/// assert_eq!(p::p(), 22);\n/// ```\npub fn p() -> u32 { b::b() }\n#[cfg(test)] mod t { #[test] fn t() { assert!(super::p() > 0) } }\n")
        s.ecrit("p/src/main.rs", 'fn main() { println!("{} {} {}", p::p(), b::autre::o(), a::a()) }\n'); s.ecrit("p/tests/i.rs", "#[test] fn i() { assert!(p::p() > 0 && a::a() > 0) }\n")
    def crate(s, n, deps, src): s.ecrit(f"{n}/Cargo.toml", f'[package]\nname = "{n}"\nversion = "0.1.0"\nedition = "2024"\n[dependencies]\n{deps}\n'); s.ecrit(f"{n}/src/lib.rs", src)
    def ecrit(s, f, t): os.makedirs(os.path.dirname(f"{s.w}/{f}"), exist_ok=True); open(f"{s.w}/{f}", "w").write(t)
    def change(s, f, a, b): t = open(f"{s.w}/{f}").read(); assert a in t, (f, a); s.ecrit(f, t.replace(a, b))
    def env(s, **e): return {**{k: v for k, v in os.environ.items() if not k.startswith(("CARGO_", "RUST")) and k != "CI"}, "RUSTC": B + "/rustc", "RUSTDOC": B + "/rustdoc", "CARGO_BUILD_RUSTC_WRAPPER": "", "CARGO_NET_OFFLINE": "true", "CARGO_MAGASIN": "0", "CARGO_SEMIS": "0", **s.e, **e}
    def cargo(s, *a, echoue=False, ou=None, **e):
        r = subprocess.run([B + "/cargo", *a], cwd=ou or s.w, env=s.env(**e), capture_output=True, text=True); assert (r.returncode != 0) == echoue, f"cargo {' '.join(a)} : code {r.returncode}\n{r.stderr[-1800:]}"; return r.stderr
    def sort(s, f="target/debug/p", ou=None): return subprocess.run([f if f[0] == "/" else f"{ou or s.w}/{f}"], capture_output=True, text=True).stdout.strip()
    def rlib(s, n, t="target/debug"): L = [f for f in glob.glob(f"{s.w}/{t}/build/{n}/*/out/lib{n}-*.rlib")]; return max(L, key=os.path.getmtime)
def mince(f): return open(f, "rb").read(8) == b"!<thin>\n"
def noms(f): return re.findall(rb"([^\n`]+?)/\n", open(f, "rb").read()[68:])
def objets(f): return sorted(os.path.basename(x) for x in glob.glob(os.path.dirname(f) + "/*.rcgu*.o"))
def propre(f):
    """les objets du dossier sont exactement ceux que la bibliothèque cite"""
    n = sorted(x.decode() for x in noms(f) if x.endswith(b".o")) if mince(f) else []; assert objets(f) == n, f"{len(objets(f))} objets à côté de {f}, {len(n)} cités"
def veut(a, b): assert a == b, f"{a!r} au lieu de {b!r}"
SORTIE = '22 [120] 11'

@cas
def simple(p):
    "premier build, modification, retrait d'une fonction, ajout d'un module"
    p.cargo("build"); veut(p.sort(), SORTIE)
    for n in "abp": f = p.rlib(n); assert mince(f), f"{n} n'est pas mince"; propre(f); assert mince(f"{p.w}/target/debug/lib{n}.rlib")
    p.change("a/src/lib.rs", "VALEUR: u32 = 10", "VALEUR: u32 = 20"); p.cargo("build"); veut(p.sort(), "42 [120] 21"); propre(p.rlib("a"))
    p.change("a/src/lib.rs", "pub fn jamais() -> u32 { 77 }", ""); p.change("a/src/lib.rs", "pub mod m {", "pub mod n { pub fn x() -> u32 { 5 } }\npub mod m {"); p.change("a/src/lib.rs", "{ m::un()", "{ n::x() + m::un()"); p.cargo("build"); veut(p.sort(), "52 [120] 26"); propre(p.rlib("a"))
    veut(p.cargo("build").count("Compiling"), 0)
@cas
def essais(p):
    "cargo test : essais, tests/, exemples de documentation"
    o = subprocess.run([B + "/cargo", "test"], cwd=p.w, env=p.env(), capture_output=True, text=True); veut(o.returncode, 0); assert "1 passed" in o.stdout.split("Doc-tests p")[1], o.stdout[-800:]
    p.change("a/src/lib.rs", "VALEUR: u32 = 10", "VALEUR: u32 = 30"); o = subprocess.run([B + "/cargo", "test", "--no-fail-fast"], cwd=p.w, env=p.env(), capture_output=True, text=True); assert "src/lib.rs - p (line 1) ... FAILED" in o.stdout.replace("p/src", "src"), o.stdout[-800:]
@cas
def copie(p):
    "la bibliothèque de target/debug, prise par rustc à la main, sur place puis copiée ailleurs"
    p.cargo("build"); p.ecrit("x.rs", "fn main() { print!(\"{}\", a::a()) }")
    shutil.copy(p.w + "/target/debug/liba.rlib", p.d + "/liba.rlib")
    for l in (p.w + "/target/debug/liba.rlib", p.d + "/liba.rlib"): r = subprocess.run([B + "/rustc", "x.rs", "-o", p.d + "/x", "--extern", "a=" + l], cwd=p.w, env=p.env(), capture_output=True, text=True); assert r.returncode == 0, r.stderr[-900:]; veut(p.sort(p.d + "/x"), "11")
@cas
def deplace(p):
    "le projet et son target changent de place"
    p.cargo("build"); os.rename(p.w, p.d + "/ailleurs"); p.w = p.d + "/ailleurs"; p.change("p/src/main.rs", "println!(\"", "println!(\"ici "); p.cargo("build"); veut(p.sort(), "ici " + SORTIE)
    p.cargo("build"); noms_ = noms(p.w + "/target/debug/liba.rlib"); assert all(os.path.exists(x) for x in noms_), noms_[:1]
@cas
def voisin(p):
    "le premier build d'un autre worktree part de celui-ci, qui disparaît ensuite"
    g = lambda *a, ou=None: subprocess.run(["git", "-c", "user.name=x", "-c", "user.email=x", *a], cwd=ou or p.w, check=True, capture_output=True); p.ecrit(".gitignore", "target\n")
    g("init", "-q"); g("add", "."); g("commit", "-qm", "x"); p.cargo("build", CARGO_SEMIS="1"); w = p.d + "/v"; g("worktree", "add", "-q", w)
    e = p.cargo("build", ou=w, CARGO_SEMIS="1"); veut(e.count("Compiling"), 0); veut(p.sort(ou=w), SORTIE); q = glob.glob(w + "/target/debug/build/a/*/out/liba-*.rlib")[0]; assert mince(q); propre(q)
    p.change("a/src/lib.rs", "VALEUR: u32 = 10", "VALEUR: u32 = 20"); p.cargo("build", CARGO_SEMIS="1"); veut(p.sort(), "42 [120] 21"); shutil.rmtree(p.w)
    t = open(w + "/b/src/lib.rs").read(); open(w + "/b/src/lib.rs", "w").write(t.replace("* 2", "* 3")); p.cargo("build", ou=w, CARGO_SEMIS="1"); veut(p.sort(ou=w), "33 [120] 11")
@cas
def types(p):
    "staticlib, cdylib et dylib faites à partir de crates minces"
    p.change("p/Cargo.toml", "[dependencies]", '[lib]\ncrate-type = ["lib", "staticlib", "cdylib"]\n[dependencies]'); p.ecrit("p/src/lib.rs", "#[unsafe(no_mangle)] pub extern \"C\" fn pour_c() -> u32 { b::b() }\npub fn p() -> u32 { b::b() }\n"); p.cargo("build"); veut(p.sort(), SORTIE)
    assert not mince(p.w + "/target/debug/libp.a"); p.ecrit("c.c", "#include <stdio.h>\nunsigned pour_c(void); int main(void) { printf(\"%u\", pour_c()); }"); shutil.copy(p.w + "/target/debug/libp.a", p.d); shutil.copy(p.w + "/target/debug/libp.so", p.d)
    for l in (["libp.a"], ["-L.", "-lp", "-Wl,-rpath," + p.d]): subprocess.run(["cc", p.w + "/c.c", "-o", "c", *(l if l[0] == "libp.a" else l), "-lm", "-lpthread", "-ldl"], cwd=p.d, check=True, capture_output=True); veut(p.sort(p.d + "/c"), "22")
    m = subprocess.run(["ar", "t", p.d + "/libp.a"], capture_output=True, text=True).stdout.split(); assert not [x for x in m if "rmeta" in x], "métadonnées dans la bibliothèque C"
@cas
def menage(p):
    "cargo clean -p, puis un build"
    p.cargo("build"); d = os.path.dirname(p.rlib("a")); p.cargo("clean", "-p", "a"); assert not os.path.exists(d) or not os.listdir(d), os.listdir(d)[:3]; p.cargo("build"); veut(p.sort(), SORTIE); propre(p.rlib("a"))
@cas
def profils(p):
    "dev, release et un profil à part, l'un après l'autre"
    p.ecrit("Cargo.toml", open(p.w + "/Cargo.toml").read() + '[profile.autre]\ninherits = "dev"\n'); p.cargo("build"); p.cargo("build", "--release"); p.cargo("build", "--profile", "autre")
    assert not mince(p.rlib("a", "target/release")) and mince(p.rlib("a", "target/autre")); p.change("a/src/lib.rs", "= 10", "= 20"); p.cargo("build", "--profile", "autre"); veut(p.sort(), SORTIE); veut(p.sort("target/autre/p"), "42 [120] 21"); p.cargo("build"); veut(p.sort(), "42 [120] 21")
@cas
def coupe(p):
    "CARGO_THIN_LIBRARIES=0, puis retour : rien ne traîne"
    p.cargo("build"); p.change("a/src/lib.rs", "= 10", "= 20"); p.cargo("build", CARGO_THIN_LIBRARIES="0"); veut(p.sort(), "42 [120] 21"); f = p.rlib("a"); assert not mince(f); propre(f); assert not glob.glob(os.path.dirname(f) + "/*.rmeta-link")
    p.change("a/src/lib.rs", "= 20", "= 30"); p.cargo("build"); veut(p.sort(), "62 [120] 31"); assert mince(p.rlib("a")); propre(p.rlib("a"))
def lieur(nom):
    def f(p):
        if not shutil.which("ld." + nom): return "absent"
        e = dict(RUSTFLAGS=f"-Clinker-features=-lld -Clinker=cc -Clink-arg=-fuse-ld={nom}"); p.cargo("build", **e); veut(p.sort(), SORTIE); p.change("a/src/lib.rs", "= 10", "= 20"); p.cargo("build", **e); veut(p.sort(), "42 [120] 21"); propre(p.rlib("a")); return "complète" if not mince(p.rlib("a")) else "mince"
    f.__name__ = nom; f.__doc__ = f"avec ld.{nom}"; return f
for n in ("bfd", "lld", "gold", "mold"): CAS.append(lieur(n))
@cas
def efface(p):
    "les objets effacés à la main : une erreur claire, puis tout se répare"
    p.cargo("build"); [os.remove(f) for f in glob.glob(p.w + "/target/debug/build/*/*/out/*.o")]; p.change("p/src/main.rs", "println!(\"", "println!(\"oui "); e = p.cargo("build", echoue=True, CARGO_RACCORD="0"); assert "have been deleted" in e, e[-900:]; p.cargo("build", CARGO_RACCORD="0"); veut(p.sort(), "oui " + SORTIE)
@cas
def c_dedans(p):
    "une crate qui contient une bibliothèque C"
    p.ecrit("a/c/x.c", "int cx(void) { return 5; }"); subprocess.run("cc -c x.c -o x.o && ar rcs libx.a x.o", shell=True, cwd=p.w + "/a/c", check=True); p.ecrit("a/build.rs", 'fn main() { println!("cargo:rustc-link-search=native={}/c", std::env::var("CARGO_MANIFEST_DIR").unwrap()); println!("cargo:rustc-link-lib=static=x") }')
    p.change("a/src/lib.rs", "{ m::un()", "{ unsafe { cx() as u32 } - 5 + m::un()"); p.ecrit("a/src/lib.rs", 'unsafe extern "C" { fn cx() -> i32; }\n' + open(p.w + "/a/src/lib.rs").read()); p.cargo("build"); veut(p.sort(), SORTIE); assert not mince(p.rlib("a")) and mince(p.rlib("b"))
@cas
def paquet(p):
    "cargo package, et une dépendance par chemin hors de l'espace de travail"
    p.cargo("package", "-p", "a", "--allow-dirty"); p.cargo("build"); veut(p.sort(), SORTIE)
@cas
def pareil(p):
    "mêmes programmes, octet pour octet, avec et sans, à froid"
    h = []
    for v in "10": shutil.rmtree(p.w + "/target", True); p.cargo("build", CARGO_THIN_LIBRARIES=v, CARGO_RACCORD="0"); h.append(hashlib.sha256(open(p.w + "/target/debug/p", "rb").read()).hexdigest()[:12])
    veut(h[0], h[1])
@cas
def corrige(p):
    "le correcteur de liens s'en sert, et donne le même programme que l'éditeur de liens"
    l = p.d + "/journal"; e = dict(CARGO_RACCORD_LOG=l, RUSTC_RACCORD_CHECK="1"); p.cargo("build", **e)
    for i in range(3): p.change("a/src/lib.rs", f"= {10 + i}", f"= {11 + i}"); p.cargo("build", **e); veut(p.sort(), f"{2 * (12 + i)} [120] {12 + i}")
    p.change("a/src/lib.rs", "pub mod m {", "pub mod z { pub fn z() -> u32 { super::jamais() } }\npub mod m {"); p.change("p/src/main.rs", "a::a())", "a::a() + a::z::z())"); p.cargo("build", **e); veut(p.sort(), "28 [120] 91")
    j = open(l).read(); assert j.count("\tpatched\t") >= 3 and "DIFFERENT" not in j and "NOT CHECKED" not in j, j[-1500:]; return f"{j.count(chr(9) + 'patched' + chr(9))} corrigés, {j.count(chr(9) + 'linked' + chr(9))} reliés"
for f in CAS:
    if len(sys.argv) > 2 and f.__name__ not in sys.argv[2:]: continue
    p = P()
    try: r = f(p); print(f"ok    {f.__name__:10} {f.__doc__}" + (f" ({r})" if r else ""), flush=True)
    except Exception as x: rates += 1; print(f"RATÉ  {f.__name__:10} {f.__doc__}\n      {(str(x) or traceback.format_exc()[-400:])[-1900:]}", flush=True)
    finally: shutil.rmtree(p.d, True)
print(f"{c} : {rates} raté(s)"); sys.exit(rates > 0)
