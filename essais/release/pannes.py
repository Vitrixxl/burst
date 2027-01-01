#!/usr/bin/env python3
"""pannes.py <chaîne> [cas…] : ce que notre lecteur de DWARF ne comprend pas, ou fait semblant de ne pas comprendre (RUSTC_MODULE_CACHE_FAIL). Aucune erreur ne doit se voir : par rapport au rustc officiel (tc/base),
mêmes messages à la compilation, une seule fois, et même sortie du programme (paniques, piles). Et le programme fait avec un cache rempli est celui d'un cache vide, à l'octet près."""
import collections, concurrent.futures, hashlib, os, re, shutil, subprocess, sys
P = os.environ.get("PARTAGE") or os.path.expanduser("~/.cache/rustc-partage"); R = os.path.expanduser("~/.cache/rustc-rapide"); tc = sys.argv[1]; voulus = sys.argv[2:]; S = f"{P}/target/pannes-{tc}"; shutil.rmtree(S, ignore_errors=True)
HAUT = """use std::panic::Location;
#[track_caller]
#[inline(never)]
fn ici(n: u32) -> u32 { println!("{n} {}", Location::caller()); std::hint::black_box(n) }
pub fn pile() -> String { let s = std::backtrace::Backtrace::force_capture().to_string(); let l: Vec<&str> = s.lines().collect(); l.windows(2).filter(|w| w[0].contains("cas::") && w[1].contains("main.rs")).map(|w| format!("{} {}\\n", w[0].trim().split(": ").last().unwrap(), w[1].trim())).collect() }
"""
BAS = """
fn main() {
    std::panic::set_hook(Box::new(|i| println!("PANIQUE {i}\\n{}", pile())));
    println!("{}", travail(3)); println!("{}", apres(4));
    let r = std::panic::catch_unwind(|| perdu(std::hint::black_box(None))); assert!(r.is_err());
}
#[inline(never)]
fn apres(x: u32) -> u32 { ici(x) + 1 }
#[inline(never)]
fn perdu(x: Option<u32>) -> u32 {
    x.unwrap()
}
"""
def asm(t, quoi="core::arch::asm!", **k): return "#[inline(never)]\nfn travail(x: u32) -> u32 {\n    let y = ici(x);\n    " + ("unsafe { core::arch::asm!(" + t + ") };" if quoi != "global" else "") + "\n    ici(y + 1)\n}\n" + ("core::arch::global_asm!(" + t + ");\n" if quoi == "global" else "")
long = "#[inline(never)]\nfn travail(x: u32) -> u32 {\n    let mut y = ici(x);\n" + "".join(f"    y ^= std::hint::black_box({i});\n" if i % 9 else f"    if y == {i * 7919 + 1000} {{ panic!(\"non {i}\") }}\n" for i in range(3000)) + "    ici(y)\n}\n"
genere = "".join(f"/// {i}\n#[inline(never)]\npub fn g{i}(x: u32) -> u32 {{\n    if x == {i} {{ panic!(\"g\") }}\n{'// vide' + chr(10) if i % 5 else ''}    ici(x)\n}}\n" for i in range(9000)) + "#[inline(never)]\nfn travail(x: u32) -> u32 { g17(x) + g8999(x) + g4444(x) }\n"
macro = """macro_rules! deux { ($($n:ident $e:expr),* $(,)?) => { $(#[inline(never)] pub fn $n(x: u32) -> u32 {
        if x == 99 { panic!("m") }
        ici(x + $e) })* }; }
deux!(aa 1,
""" + "\n" * 70 + "    bb 2, cc\n    3,);\n#[inline(never)]\nfn travail(x: u32) -> u32 {\n    macro_rules! dedans { ($b:block) => { fn cache(x: u32) -> u32 $b } }\n    dedans!({\n        let x = 1;\n        x + line!()\n    });\n    aa(x) + bb(x) + cc(x) + cache(x)\n}\n"
CAS = {
    "simple": asm('"nop"'), "loc": asm('".loc 1 77 3", "nop"'), "loc-loin": asm('".loc 1 2147483900 3", "nop"'), "file": asm('".file \\"autre.s\\"", ".loc 1 5", "nop"'), "line-octets": asm('".pushsection .debug_line,\\"\\",@progbits", ".byte 1, 2, 3", ".popsection", "nop"'),
    "info-octets": asm('".pushsection .debug_info,\\"\\",@progbits", ".long 8", ".short 4", ".long 0", ".byte 8", ".byte 1", ".popsection", "nop"'), "abbrev-octets": asm('".pushsection .debug_abbrev,\\"\\",@progbits", ".byte 1, 17, 0, 0, 0, 0", ".popsection", "nop"'),
    "line-autre": asm('".pushsection .debug_line,\\"G\\",@progbits,essai,comdat", ".byte 9", ".popsection", "nop"'), "avertit": asm('".warning \\"attention\\"", "nop"'), "avertit-loc": asm('".warning \\"attention\\"", ".pushsection .debug_line,\\"\\",@progbits", ".byte 1", ".popsection"'),
    "global-loc": asm('".pushsection .text.essai,\\"ax\\",@progbits", ".globl essai", "essai:", "ret", ".popsection"', "global"), "global-info": asm('".pushsection .debug_info,\\"\\",@progbits", ".long 8", ".short 4", ".long 0", ".byte 8", ".byte 1", ".popsection"', "global"), "global-line": asm('".pushsection .debug_line,\\"\\",@progbits", ".long 2", ".short 99", ".popsection"', "global"),
    "longue": long, "genere": genere, "macros": macro, "inutile": asm('"nop"') + "fn jamais() {\n    let x = 1;\n}\n",
}
VAR = [("normal", {}), ("tout échoue", {"RUSTC_MODULE_CACHE_FAIL": "cgu"}), ("positions refusées", {"RUSTC_MODULE_CACHE_FAIL": "locations"})]
def essai(cas, debug, unites):
    d = f"{S}/{cas}-{debug}-{unites}"; os.makedirs(d + "/src"); open(d + "/Cargo.toml", "w").write(f'[package]\nname = "cas"\nversion = "0.1.0"\nedition = "2021"\n[profile.release]\ndebug = {debug}\ncodegen-units = {unites}\n[workspace]\n')
    def source(k): open(d + "/src/main.rs", "w").write(HAUT + "\n" * k + CAS[cas] + BAS)
    def fait(ch, t, **e):
        B = f"{R}/tc/base/bin" if ch == "base" else f"{P}/tc/{ch}/bin"; env = {k: v for k, v in os.environ.items() if not k.startswith(("CARGO", "RUST", "LD_LIB"))}; env.update(RUSTC=B + "/rustc", CARGO_BUILD_RUSTC_WRAPPER="", CARGO_TARGET_DIR=f"{d}/{t}", RUSTFLAGS="-Clinker-features=-lld " + os.environ.get("FLAGS", ""), CARGO_MAGASIN="0", CARGO_SEMIS="0", CARGO_TERM_COLOR="never", CARGO_BUILD_JOBS="2", CARGO_INCREMENTAL="0", RUSTC_MODULE_CACHE_LOG=f"{d}/journal", **e)
        if ch == "base": env["LD_LIBRARY_PATH"] = f"{R}/tc/base/lib"
        else: env["CARGO_RELEASE_GRAPH"] = "1" if os.environ.get("GRAPHE") else "0"
        if ch != "base" and os.environ.get("GRAPHE"): env["RUSTC_RELEASE_GRAPH"] = "1"
        open(d + "/journal", "w").close(); os.utime(d + "/src/main.rs"); c = f"{P}/tc/{tc}/bin/cargo"; r = subprocess.run(["nice", "-n", "19", c, "build", "--release"], cwd=d, env=env, capture_output=True, text=True); m = "\n".join(l for l in r.stderr.splitlines() if not re.search(r"Compiling|Finished|Blocking", l)); m = re.sub(r"cas\.[0-9a-f]+-cgu\.\w+", "UNITE", m)
        if r.returncode: return ("échec", m, None, [])
        x = f"{d}/{t}/release/cas"; o = subprocess.run([x], capture_output=True, text=True, timeout=60); return (o.returncode, m, o.stdout, [l.split("\t") for l in open(d + "/journal")], hashlib.md5(open(x, "rb").read()).hexdigest())
    mal = []; vus = collections.Counter(); source(0); o0 = fait("base", "o"); source(3); o3 = fait("base", "o")
    for nom, e in VAR:
        t = "t" + nom[:3]; source(0); a = fait(tc, t, **e); source(3); b = fait(tc, t, **e); shutil.rmtree(f"{d}/{t}", ignore_errors=True); c = fait(tc, t, **e); shutil.rmtree(f"{d}/{t}", ignore_errors=True)
        for l in a[3] + b[3] + c[3]:
            if l[0] in ("lines", "locations"): vus[nom, l[1]] += 1
            if l[:2] == ["graph", "found"]: vus[nom, "unité reprise par le graphe"] += 1
        for quoi, x, y in (("officiel", a, o0), ("officiel, 3 lignes plus bas", b, o3)):
            if x[1] != y[1]: mal.append(f"{nom}, messages ({quoi}) :\n{x[1][:700]}\n--- attendu\n{y[1][:700]}")
            if cas == "info-octets": x, y = (z[:2] + (re.sub(r"(?m)^\S*cas::.*\n", "", str(z[2])),) for z in (x, y))  # le débogage est abîmé : la pile s'arrête n'importe où, avec le rustc officiel aussi
            if (x[0], x[2]) != (y[0], y[2]): mal.append(f"{nom}, programme ({quoi}) : {x[0]} {str(x[2])[:900]}\n--- attendu\n{y[0]} {str(y[2])[:900]}")
        if b[2:3] + b[4:] != c[2:3] + c[4:]: mal.append(f"{nom} : octets différents d'un cache vide")
    shutil.rmtree(d) if not mal else None; return cas, debug, unites, mal, vus, o0
L = [(c, g, u) for c in CAS for g in (0, 1, 2) for u in (16, 1) if not voulus or c in voulus]; n = 0; tout = collections.Counter()
with concurrent.futures.ThreadPoolExecutor(int(os.environ.get("FILS", "3"))) as ex:
    for cas, g, u, mal, vus, o in ex.map(lambda x: essai(*x), L):
        n += bool(mal); tout.update({k: v for k, v in vus.items()}); print(f"{cas:14} debug {g} unités {u:2} : {'ÉCART' if mal else 'pareil'}   officiel {o[0]}, {len(str(o[1]).splitlines())} lignes de messages   {'; '.join(f'{a} : {b} × {k}' for (a, b), k in sorted(vus.items()) if a == 'normal')}", flush=True)
        for m in mal[:3]: print("   " + m.replace("\n", "\n   "))
print(f"{len(L)} cas, {n} en écart ; détours : {dict(tout)}"); sys.exit(bool(n))
