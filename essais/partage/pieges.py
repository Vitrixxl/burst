#!/usr/bin/env python3
"""pieges.py <chaîne> [filtre] : ce qui pourrait distinguer un programme d'essai relié à des bibliothèques partagées d'un programme ordinaire. Chaque piège est un petit espace de travail
(`a` et `b` : des dépendances ; `t` : la crate qui a les essais). Mêmes sorties, mêmes messages avec et sans CARGO_SHARED_TESTS=0, et le chemin pris est celui qu'on attend."""
import os, re, shutil, subprocess, sys, tempfile
R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); T = f"{R}/tc/{sys.argv[1]}/bin"; filtre = sys.argv[2] if len(sys.argv) > 2 else ""
CC = '''fn main() { let o = std::env::var("OUT_DIR").unwrap(); let l = |c: &str, a: &[&str]| assert!(std::process::Command::new(c).args(a).status().unwrap().success());
 l("cc", &["-c", "-O1", "-fPIC", "src/n.c", "-o", &format!("{o}/n.o")]); let _ = std::fs::remove_file(format!("{o}/libNOM.a")); l("ar", &["crsD", &format!("{o}/libNOM.a"), &format!("{o}/n.o")]);
 println!("cargo:rustc-link-search=native={o}\\ncargo:rustc-link-lib=static=NOM\\ncargo:rerun-if-changed=src/n.c"); }'''
VIDE = {"a": "pub fn a() -> i32 { 1 }", "b": "pub fn b() -> i32 { a::a() + 1 }", "t": "pub fn t() -> i32 { b::b() + a::a() }\n#[test] fn x() { assert_eq!(t(), 3); }"}
CTOR = '#![allow(suspicious_runtime_symbol_definitions)]\n#[used] #[unsafe(link_section = ".init_array")] static I: extern "C" fn() = { extern "C" fn i() { unsafe extern "C" { fn write(f: i32, p: *const u8, n: usize) -> isize; } unsafe { write(1, b"init %s\\n".as_ptr(), 7); } } i };\n'
P = {
 # nom : (fichiers, chemin attendu pour les essais de t : linked ou un bout du motif de refus, options)
 "simple": (VIDE, "linked", {}),
 "malloc remplacé en C": ({"a": "unsafe extern \"C\" { fn compte() -> i32; }\npub fn a() -> i32 { unsafe { compte() } }", "a.c": "#include <stddef.h>\nstatic char tas[1<<26]; static size_t p; static int n; void *malloc(size_t s) { n++; p = (p + 15) & ~15ul; void *r = tas + p; *(size_t *)r = s; p += s + 16; return (char *)r + 16; }\nvoid free(void *x) {}\nvoid *calloc(size_t a, size_t b) { return malloc(a * b); }\nvoid *realloc(void *x, size_t s) { char *r = malloc(s); if (x) { size_t v = ((size_t *)x)[-2]; for (size_t i = 0; i < v && i < s; i++) r[i] = ((char *)x)[i]; } return r; }\nint compte(void) { return n > 0; }\n",
    "b": VIDE["b"], "t": "#[test] fn x() { let v: Vec<String> = (0..99).map(|x| x.to_string()).collect(); assert_eq!(v.len(), 99); assert_eq!(b::b(), 2); println!(\"{}\", std::fs::canonicalize(\".\").is_ok()); }"}, "symbol of the system", {}),
 "code avant main, une crate": ({**VIDE, "a": CTOR % "a" + VIDE["a"]}, "linked", {}),
 "code avant main, deux crates": ({**VIDE, "a": CTOR % "a" + VIDE["a"], "b": CTOR % "b" + VIDE["b"]}, "runs before", {}),
 "code C avant main, pas utilisé": ({**VIDE, "a.c": "#include <unistd.h>\n__attribute__((constructor)) static void c(void) { write(1, \"C\\n\", 2); }\nint jamais(void) { return 1; }\n"}, "runs before", {}),
 "même symbole dans deux crates": ({**VIDE, "a": VIDE["a"] + "\n#[unsafe(no_mangle)] pub extern \"C\" fn pareil() -> i32 { 1 }", "b": "pub fn b() -> i32 { a::a() + 1 }\n#[unsafe(no_mangle)] pub extern \"C\" fn pareil() -> i32 { 2 }"}, "defined more than once", {}),
 "section partagée entre crates": ({"a": "#[used] #[unsafe(link_section = \"liste\")] static X: u32 = 1;\npub fn a() -> i32 { 1 }", "b": "#[used] #[unsafe(link_section = \"liste\")] static X: u32 = 2;\npub fn b() -> i32 { a::a() + 1 }",
    "t": "#[used] #[unsafe(link_section = \"liste\")] static X: u32 = 4;\nunsafe extern \"C\" { #[link_name = \"__start_liste\"] static D: u32; #[link_name = \"__stop_liste\"] static F: u32; }\n#[test] fn x() { let n = (&raw const F as usize - &raw const D as usize) / 4; println!(\"{n}\"); assert_eq!((b::b(), n), (2, 3)); }"}, "limits of a section", {}),
 "symbole introuvable": ({**VIDE, "b": "unsafe extern \"C\" { fn absente() -> i32; }\npub fn b() -> i32 { unsafe { absente() } }"}, "the linker says", {}),
 "fonction C cachée, appelée par un générique": ({"a": "unsafe extern \"C\" { fn cachee(x: i32) -> i32; }\npub fn a<T: Into<i32>>(x: T) -> i32 { unsafe { cachee(x.into()) } }", "a.c": "__attribute__((visibility(\"hidden\"))) int cachee(int x) { return x * 3; }\n", "b": "pub fn b() -> i32 { a::a(2i16) }",
    "t": "#[test] fn x() { assert_eq!((b::b(), a::a(5u8)), (6, 15)); }"}, "linked", {}),
 "allocateur des essais": ({**VIDE, "t": "struct A; static N: std::sync::atomic::AtomicUsize = std::sync::atomic::AtomicUsize::new(0);\nunsafe impl std::alloc::GlobalAlloc for A { unsafe fn alloc(&self, l: std::alloc::Layout) -> *mut u8 { N.fetch_add(1, std::sync::atomic::Ordering::Relaxed); unsafe { std::alloc::System.alloc(l) } } unsafe fn dealloc(&self, p: *mut u8, l: std::alloc::Layout) { unsafe { std::alloc::System.dealloc(p, l) } } }\n#[global_allocator] static G: A = A;\n#[test] fn x() { let n = N.load(std::sync::atomic::Ordering::Relaxed); let s = b::texte(); assert!(N.load(std::sync::atomic::Ordering::Relaxed) > n); println!(\"{s}\"); }",
    "b": VIDE["b"] + "\npub fn texte() -> String { format!(\"{}!\", a::a()) }"}, "linked", {}),
 "allocateur d'une dépendance": ({**VIDE, "a": VIDE["a"] + "\n#[global_allocator] static G: std::alloc::System = std::alloc::System;"}, "linked", {}),
 "états partagés entre crates": ({"a": "use std::cell::RefCell; use std::sync::Mutex; use std::any::{Any, TypeId};\npub static M: Mutex<Vec<i32>> = Mutex::new(Vec::new());\npub struct D(pub i32); impl Drop for D { fn drop(&mut self) { M.lock().unwrap().push(self.0); } }\nthread_local! { pub static L: RefCell<Vec<D>> = const { RefCell::new(Vec::new()) }; }\n#[inline] pub fn suivant() -> i32 { static N: std::sync::atomic::AtomicI32 = std::sync::atomic::AtomicI32::new(0); N.fetch_add(1, std::sync::atomic::Ordering::SeqCst) }\npub fn genre<T: Any>() -> TypeId { TypeId::of::<T>() }\npub fn f() {}\npub fn adresse() -> usize { f as fn() as usize }",
    "b": "pub fn b() { a::L.with(|l| l.borrow_mut().push(a::D(a::suivant()))); }\npub fn genre() -> std::any::TypeId { a::genre::<Vec<a::D>>() }\npub fn adresse() -> usize { a::f as fn() as usize }",
    "t": "#[test] fn x() { std::thread::spawn(|| { b::b(); a::L.with(|l| l.borrow_mut().push(a::D(a::suivant() + 10))); b::b(); }).join().unwrap(); assert_eq!(*a::M.lock().unwrap(), [0, 11, 2]); assert_eq!(b::genre(), a::genre::<Vec<a::D>>()); assert_eq!((b::adresse(), a::adresse()), (a::f as fn() as usize, a::f as fn() as usize)); }"}, "linked", {}),
 "panique à travers les crates": ({"a": "pub fn a(f: &dyn Fn(i32)) { f(1) }\npub struct G(pub &'static str); impl Drop for G { fn drop(&mut self) { println!(\"fin {}\", self.0); } }", "b": "pub fn b(x: Option<i32>) -> i32 { let _g = a::G(\"b\"); x.unwrap() }",
    "t": "#[test] fn rattrapee() { let r = std::panic::catch_unwind(|| { let _g = a::G(\"t\"); a::a(&|_| { b::b(None); }) }); assert!(r.is_err()); }\n#[test] fn ratee() { a::a(&|x| assert_eq!(b::b(Some(x)), 2, \"faux\")); }\n#[test] #[should_panic(expected = \"unwrap\")] fn voulue() { b::b(None); }"}, "linked", {"code": 101}),
 "panic = abort": (VIDE, "linked", {"toml": "[profile.dev]\npanic = \"abort\"\n"}),
 "sans débogage": ({**VIDE, "t": "#[inline(never)] fn ici() -> String { std::backtrace::Backtrace::force_capture().to_string() }\n#[test] fn x() { let p = b::pile(&|| ici()); for n in [\"ici\", \"pile\"] { println!(\"{n} {}\", p.lines().filter(|l| l.contains(n)).count()); } println!(\"{}\", p.lines().filter(|l| !l.contains(\"/\")).map(|l| l.split_once(\": \").map_or(l, |x| x.1)).collect::<Vec<_>>().join(\"|\")); }", "b": VIDE["b"] + "\n#[inline(never)] pub fn pile(f: &dyn Fn() -> String) -> String { f() }"}, "linked", {"toml": "[profile.dev]\ndebug = 0\n"}),
 "sans symboles": ({**VIDE, "t": "#[inline(never)] fn ici() -> String { std::backtrace::Backtrace::force_capture().to_string() }\n#[test] fn x() { let p = b::pile(&|| ici()); for n in [\"ici\", \"pile\"] { println!(\"{n} {}\", p.lines().filter(|l| l.contains(n)).count()); } println!(\"{}\", p.lines().filter(|l| !l.contains(\"/\")).map(|l| l.split_once(\": \").map_or(l, |x| x.1)).collect::<Vec<_>>().join(\"|\")); }", "b": VIDE["b"] + "\n#[inline(never)] pub fn pile(f: &dyn Fn() -> String) -> String { f() }"}, "unusual target or option", {"toml": "[profile.dev]\nstrip = true\n"}),
 "pile d'appels": ({**VIDE, "t": "#[inline(never)] fn ici() -> String { std::backtrace::Backtrace::force_capture().to_string() }\n#[test] fn x() { let p = b::pile(&|| ici()); for n in [\"ici\", \"pile\"] { println!(\"{n} {}\", p.lines().filter(|l| l.contains(n)).count()); } println!(\"{}\", p.lines().filter(|l| !l.contains(\"/\")).map(|l| l.split_once(\": \").map_or(l, |x| x.1)).collect::<Vec<_>>().join(\"|\")); }", "b": VIDE["b"] + "\n#[inline(never)] pub fn pile(f: &dyn Fn() -> String) -> String { f() }"}, "linked", {}),
 "essais optimisés": (VIDE, "aucun lien", {"toml": "[profile.dev]\nopt-level = 1\n"}),
 "se copie ailleurs et se relance": ({**VIDE, "t": VIDE["t"] + "\n#[test] fn y() { if std::env::var(\"FILS\").is_ok() { println!(\"fils {}\", t()); return; } let d = std::env::temp_dir().join(format!(\"copie-{}\", std::process::id())); std::fs::copy(std::env::current_exe().unwrap(), &d).unwrap(); let o = std::process::Command::new(&d).args([\"y\", \"--exact\", \"--nocapture\"]).env_clear().env(\"FILS\", \"1\").output().unwrap(); std::fs::remove_file(&d).unwrap(); print!(\"{}\", String::from_utf8_lossy(&o.stdout)); assert!(o.status.success(), \"{o:?}\"); }"}, "linked", {}),
 "chemin avec des espaces et des accents": (VIDE, "linked", {"dossier": "un été à moi"}),
 "chemin avec une virgule": (VIDE, "unusual path", {"dossier": "un,deux"}),
 "bibliothèque dynamique de Rust": ({**VIDE, "a.toml": "[lib]\ncrate-type = [\"dylib\"]\n"}, "unusual target or option", {"env": {"RUSTFLAGS": "-Clinker-features=-lld -Cprefer-dynamic"}}),
 "argument d'édition de liens": ({**VIDE, "t.build": "fn main() { println!(\"cargo:rustc-link-arg=-Wl,-z,nodelete\"); }"}, "unusual target or option", {}),
 "avertissement de l'éditeur de liens": ({**VIDE, "a": "#[link(name = \"m\")] unsafe extern \"C\" { fn cbrt(x: f64) -> f64; }\npub fn a() -> i32 { unsafe { cbrt(1.0) as i32 } }"}, "linked", {}),
 "bibliothèque du système et code C": ({**VIDE, "a": "#[link(name = \"z\")] unsafe extern \"C\" { fn zlibVersion() -> *const u8; }\nunsafe extern \"C\" { fn visible() -> i32; }\npub fn a() -> i32 { unsafe { !zlibVersion().is_null() as i32 * visible() } }", "a.c": "int visible(void) { return 1; }\n"}, "a system library that could", {}),
 "crate de macros": ({"m": "extern crate proc_macro;\n#[proc_macro] pub fn m(x: proc_macro::TokenStream) -> proc_macro::TokenStream { x }\nfn aide() -> i32 { 4 }\n#[test] fn dans_la_macro() { assert_eq!(aide(), 4); }", **VIDE, "t": VIDE["t"] + "\n#[test] fn y() { assert_eq!(m::m!(3), t()); }"}, "linked", {}),
 "éditeur de liens lld": (VIDE, "linked", {"env": {"CARGO_TARGET_X86_64_UNKNOWN_LINUX_GNU_LINKER": "cc", "RUSTFLAGS": "-Clinker-features=-lld -Clink-arg=-fuse-ld=lld"}, "faut": "ld.lld"}),
 "éditeur de liens bfd": (VIDE, "linked", {"env": {"CARGO_TARGET_X86_64_UNKNOWN_LINUX_GNU_LINKER": "cc"}}),
 "par LLVM": (VIDE, "linked", {"env": {"RUSTC_DEV_BACKEND": "llvm"}}),
}
def essaie(nom):
    f, attendu, opt = P[nom]; base = tempfile.mkdtemp(prefix="pieges-", dir=R + "/target"); w = f"{base}/{opt.get('dossier', 'w')}"; os.makedirs(w); pb = []; crates = [c for c in ("m", "a", "b", "t") if c in f]
    try:
        if opt.get("faut") and not shutil.which(opt["faut"]): return f"pas essayé : pas de {opt['faut']}", []
        open(w + "/Cargo.toml", "w").write(f"[workspace]\nresolver = \"3\"\nmembers = {crates}\n".replace("'", '"') + opt.get("toml", ""))
        for c in crates:
            os.makedirs(f"{w}/{c}/src"); deps = "".join(f'{d} = {{ path = "../{d}" }}\n' for d in {"m": "", "a": "", "b": "a", "t": "ab" + "m" * ("m" in crates)}[c])
            open(f"{w}/{c}/Cargo.toml", "w").write(f'[package]\nname = "{c}"\nversion = "0.1.0"\nedition = "2024"\n' + ("[lib]\nproc-macro = true\n" if c == "m" else f.get(c + ".toml", "")) + "[dependencies]\n" + deps); open(f"{w}/{c}/src/lib.rs", "w").write(f[c])
            if c + ".c" in f: open(f"{w}/{c}/src/n.c", "w").write(f[c + ".c"]); open(f"{w}/{c}/build.rs", "w").write(CC.replace("NOM", c + "_c"))
            if c + ".build" in f: open(f"{w}/{c}/build.rs", "w").write(f[c + ".build"])
        def lance(partage, cible, plus=()):
            log = f"{base}/log-{cible}"; open(log, "w").close(); env = {k: v for k, v in os.environ.items() if not k.startswith(("CARGO", "RUST"))}
            env.update(CARGO_BUILD_RUSTC_WRAPPER="", RUSTC=T + "/rustc", CARGO_NET_OFFLINE="true", CARGO_TERM_COLOR="never", RUSTFLAGS="-Clinker-features=-lld", CARGO_BUILD_JOBS="4", CARGO_MAGASIN="0", CARGO_SEMIS="0", CARGO_TARGET_DIR=f"{w}/{cible}", CARGO_SHARED_TESTS=partage, LC_ALL="C", RUSTC_SHARED_LINK_LOG=log, RUST_BACKTRACE="1"); env.update(opt.get("env", {}))
            r = subprocess.run([T + "/cargo", "test", "--no-fail-fast", "--workspace", "--all-targets", *plus, "--", "--nocapture", "--test-threads=1"], cwd=w, env=env, capture_output=True, text=True); t = "\n--- err, lignes triées\n".join((r.stdout, "\n".join(sorted(r.stderr.splitlines()))))
            for x, y in ((r"\(\d+\)", "(N)"), (r"finished in [\d.]+s", "finished"), (r"in [\d.]+s", "in Ns"), (cible + "/", "CIBLE/"), (r"[0-9a-f]{16}", "H"), (r"rustc[A-Za-z0-9]{6}/", "rustcX/"), (r"\.[0-9a-z]+\.[0-9a-z]+\.rcgu", ".X.rcgu"), (r"/proc/self/fd/\d+", "FD")): t = re.sub(x, y, t)
            t = "\n".join(sorted(l for l in t.splitlines() if not re.match(r"\s+(Compiling|Finished|Blocking|Running|Doc-tests)", l)) if r.returncode and "could not compile" in t else [l for l in t.splitlines() if not re.match(r"\s+(Compiling|Finished|Blocking)", l)])
            return r.returncode, t, [[x[0], x[2], ""] if x[0] != "static" else x for x in (l.rstrip("\n").split("\t") for l in open(log))]
        a, b = lance("1", "cible-un"), lance("0", "cible-deux")
        if a[:2] != b[:2]: pb.append(f"écart : codes {a[0]} et {b[0]}\n" + "\n".join(f"  {x}\n  {y}   <- ordinaire" for x, y in zip(a[1].splitlines() + [""] * 9, b[1].splitlines() + [""] * 9) if x != y)[:3000])
        if (a[0] != opt.get("code", 0)) and "introuvable" not in nom and "même symbole" not in nom: pb.append(f"code {a[0]}\n{a[1][-2500:]}")
        if b[2]: pb.append("CARGO_SHARED_TESTS=0 ne coupe rien")
        t = [x for x in a[2] if re.search(r"/t-[0-9a-f]{16}$", x[1])]; chemin = t[0][0] if t and t[0][0] == "linked" else t[0][2] if t else "aucun lien"
        if attendu not in chemin: pb.append(f"chemin « {chemin} » au lieu de « {attendu} »")
        # un corps change : même résultat, et les programmes que ça ne concerne pas sont repris sans éditeur de liens
        if a[0] == 0 and "a" in f:
            for sens in (1, -1):
                s = open(f"{w}/a/src/lib.rs").read(); open(f"{w}/a/src/lib.rs", "w").write(s + "\n#[allow(dead_code)] fn neuve() -> i32 { 5 }\n" if sens > 0 else s.replace("\n#[allow(dead_code)] fn neuve() -> i32 { 5 }\n", "")); c = lance("1", "cible-un")
                if c[:2] != a[:2]: pb.append(f"après une modification ({sens}) : {c[1][-1500:]}")
                genres = {x[0] for x in c[2]}
            if attendu == "linked" and "reused" not in genres: pb.append(f"après une modification, aucun programme repris : {c[2]}")
        return chemin[:90], pb
    finally: shutil.rmtree(base, ignore_errors=True)
mal = 0; noms = [n for n in P if filtre in n]
for n in noms:
    try: chemin, pb = essaie(n)
    except Exception as e: chemin, pb = "", [f"{type(e).__name__} : {e}"]
    print(f"{n:46} {'ÉCHEC' if pb else 'ok   '} {chemin}", flush=True); mal += bool(pb)
    for p in pb: print("     " + p.replace("\n", "\n     "))
print(f"{len(noms)} pièges, {mal} en échec"); sys.exit(bool(mal))
