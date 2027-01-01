#!/usr/bin/env python3
"""raccord.py <chaîne> [-j N] [-k filtre] [--garde] [--linker chemin] : un programme corrigé doit faire ce que fait le même construit à froid sans correction.

Chaque cas est une suite de modifications d'un petit projet, avec ce qui doit se passer au lien du programme : C (corrigé) ou L (relié en entier). Après chacune :
sorties, traces (RUST_BACKTRACE 0, 1, full) et `gdb` comparés à un build à froid fait avec CARGO_RACCORD=0, au même endroit ; rustc compare aussi chaque programme à
celui de l'éditeur de liens (RUSTC_RACCORD_CHECK). Puis les cas tordus : programme en cours d'exécution, build tué, programme touché par un autre outil…"""
import argparse, concurrent.futures as cf, os, re, shutil, signal, subprocess, sys, tempfile, time
ICI = os.path.dirname(os.path.abspath(__file__)); R = os.path.dirname(os.path.dirname(ICI))
a = argparse.ArgumentParser(); a.add_argument("chaine"); a.add_argument("-j", type=int, default=4); a.add_argument("-k", default=""); a.add_argument("--garde", action="store_true")
a.add_argument("--linker", default=os.path.expanduser("~/.cargo/cc-rapide")); a.add_argument("--ou", default=None); a.add_argument("--libre", action="store_true", help="sans exiger qu'un lien soit corrigé ou refait : pour un autre éditeur de liens"); a.add_argument("--sans-controle", action="store_true", help="sans la comparaison faite par rustc"); a.add_argument("--long", type=int, default=700); a.add_argument("--semis", action="store_true", help="avec le semis, qui change le débogage"); o = a.parse_args()
T = f"{R}/tc/{o.chaine}/bin"; O, M, N, C = "outil/src/lib.rs", "src/main.rs", "natif/src/lib.rs", "natif/src/natif.c"; FIN = "// ajouts\n"
ENV = {k: v for k, v in os.environ.items() if not k.startswith(("CARGO", "RUST"))}
ENV.update(CARGO_BUILD_RUSTC_WRAPPER="", RUSTC=f"{T}/rustc", CARGO_NET_OFFLINE="true", CARGO_TERM_COLOR="never", CARGO_BUILD_JOBS="3", RUSTFLAGS="-Clinker-features=-lld", CARGO_MAGASIN="0", DEBUGINFOD_URLS="")
if o.linker != "cc": ENV["CARGO_TARGET_X86_64_UNKNOWN_LINUX_GNU_LINKER"] = o.linker
if not o.semis: ENV["CARGO_SEMIS"] = "0"
def aj(t): return [(O, FIN, t + "\n" + FIN)]
def dans(t): return [(O, "    COMPTE", t + " COMPTE")] if 0 else [(O, "pub fn compte() -> u32 { ", "pub fn compte() -> u32 { " + t + " ")]
# LLVM et Cranelift ne donnent pas le même débogage ni les mêmes traces, et à froid une crate n'est pas faite par le même : seulement ce que dit le programme
AUTRE_MOTEUR = {"assembleur global ajouté", "crate qui passe à LLVM et revient"}
CAS = {  # nom : [(modifications, ce qui doit arriver)…]
 "constante": [([(O, "x * 2 + 1", "x * 3 + 1")], "C")],
 "lignes ajoutées avant": [([(O, "use std::cell::Cell;", "// un\n// deux\nuse std::cell::Cell;")], "C")],
 "fonction qui grandit, rétrécit, grandit": [([(O, "{ x * 2 + 1 }", '{ let y = x * 3; if y > 100000 { panic!("énorme {y}") } println!("dedans {y}"); y + 1 }')], "C"), ([(O, 'println!("dedans {y}"); ', "")], "C"),
    ([(O, "let y = x * 3;", 'let y = x * 4; for i in 0..2 { println!("{i} {y} {}", x + i); } println!("et {y:?}");')], "C")],
 "le programme lui-même": [([(M, "calcule(20)", "calcule(21) + 1")], "C"), ([(M, "let v: Vec<u64>", 'println!("une ligne de plus {:?}", nom(2)); let v: Vec<u64>')], "C")],
 "fonction ajoutée, appelée, retirée, remise": [(aj("pub fn neuve(x: u32) -> u32 { x * 7 }") + dans("neuve(2);"), "C"), (dans('println!("{}", neuve(3));'), "C"), ([(O, "pub fn neuve(x: u32) -> u32 { x * 7 }\n", ""), (O, 'println!("{}", neuve(3)); neuve(2); ', "")], "C"),
    (aj("pub fn neuve(x: u32) -> u32 { x * 8 + 1 }") + dans('println!("{}", neuve(3));'), "C")],
 # une fonction qui cesse d'être un symbole public, ou le devient : elle doit encore être retrouvée à la modification d'après
 "publique, puis locale, puis changée": [([(O, "pub fn calcule(x: u64) -> u64 {", "#[inline]\npub fn calcule(x: u64) -> u64 {")], None), ([(O, "x * 2 + 1", "x * 3 + 1")], None), ([(O, "#[inline]\n", "")], None), ([(O, "x * 3 + 1", "x * 4 + 2")], None)],
 "privée, montrée, cachée, changée": [(aj("fn aide(x: u32) -> u32 { x * 7 }") + dans('println!("{}", aide(2));'), "C"), ([(O, "\nfn aide(", "\npub fn aide(")], None), ([(O, "{ x * 7 }", "{ x * 8 }")], None), ([(O, "\npub fn aide(", "\nfn aide(")], None), ([(O, "{ x * 8 }", "{ x * 9 + 1 }")], None),
    ([(M, "let v: Vec<u64>", "println!(\"{}\", outil::aide(5)); let v: Vec<u64>"), (O, "\nfn aide(", "\npub fn aide(")], None), ([(O, "{ x * 9 + 1 }", "{ x * 10 }")], None)],
 "générique, autres types": [([(O, "montre(&x) +", 'montre(&(x, "deux")) + &montre(&vec![1u16, 2]) + &montre(&x) +')], "C"), ([(O, 'format!("<{:?}>"', 'format!("[{:#?}]"')], "C")],
 "générique sur un type neuf": [(aj("#[derive(Debug, Clone, PartialEq)]\npub struct Neuf { a: u8, b: Option<String> }") + dans('println!("{}", montre(&Neuf { a: 1, b: Some("x".into()) }));'), "C")],
 "méthode d'un trait changée": [([(O, "self.0 * self.0 * 3.0", "self.0 * self.0 * 3.5 + 1.0")], "C")],
 "méthode par défaut ajoutée": [([(O, "fn double(&self)", 'fn triple(&self) -> f64 { self.aire() * 3.0 } fn double(&self)'), (M, "f.double())", "f.double() + f.triple())")], "C")],
 "nouvelle implémentation": [(aj('pub struct Trait_(f64);\nimpl Forme for Trait_ { fn aire(&self) -> f64 { 0.5 } fn nom(&self) -> String { format!("trait {}", self.0) } }\nimpl Drop for Trait_ { fn drop(&mut self) { println!("trait parti"); } }') + [(O, "Box::new(Rond(1.0))]", "Box::new(Rond(1.0)), Box::new(Trait_(4.0))]")], "C")],
 "chaînes d'une statique": [([(O, '"trois"]', '"TROIS"]')], "C"), ([(O, '"un", "deux"', '"premier", "un nom bien plus long"')], "C")],
 "statique de la même taille": [([(O, "AtomicU32::new(5)", "AtomicU32::new(50)")], "C")],
 "statique qui grandit": [([(O, '[&str; 3] = ["un"', '[&str; 4] = ["zéro", "un"')], "L"), ([(O, "x * 2 + 1", "x * 5 + 1")], "C")],
 "statiques neuves": [(dans("static NEUVE: AtomicU32 = AtomicU32::new(70); static ZERO: [AtomicU32; 9] = [const { AtomicU32::new(0) }; 9]; ZERO[3].fetch_add(2, Relaxed); println!(\"{} {}\", NEUVE.fetch_add(1, Relaxed), ZERO[3].load(Relaxed));"), "C"), ([(O, "AtomicU32::new(70)", "AtomicU32::new(71)")], "C")],
 "statique neuve avec des adresses": [(dans('static NOMS: [&str; 2] = ["x", "y"]; println!("{}", NOMS[(COMPTE.load(Relaxed) % 2) as usize]);'), "C")],
 "statique modifiable avec des adresses": [(dans('static NOMS: std::sync::Mutex<&str> = std::sync::Mutex::new("départ"); println!("{}", NOMS.lock().unwrap()); *NOMS.lock().unwrap() = "après";'), "L")],
 "tableau constant": [([(O, "&[2, 3, 5, 7]", "&[2, 3, 5, 7, 11, 13]")], "C"), ([(O, "&[2, 3, 5, 7, 11, 13]", "&[1]")], "C")],
 "variable de fil, usage": [([(O, "f.set(f.get() + 1)", "f.set(f.get() * 2)")], "C")],
 "variable de fil, valeur": [([(O, "Cell::new(7)", "Cell::new(8)")], "C")],
 # notre générateur partage les constantes identiques d'un module : la chaîne de l'une change, pas celle de l'autre
 "chaîne partagée avec une variable de fil": [(dans('thread_local! { static PART: Cell<&\'static str> = const { Cell::new("partagée") }; } let s: &str = std::hint::black_box("partagée"); println!("{} {s}", PART.with(|c| c.get()));'), "L"), ([(O, 'black_box("partagée")', 'black_box("PARTAGÉE")')], None), ([(O, 'Cell::new("partagée")', 'Cell::new("PartAgée")')], "L")],
 "chaîne partagée avec une section": [([(M, "    casse(std::hint", '    let m: &str = std::hint::black_box("premier mot"); println!("{m}");\n    casse(std::hint')], None), ([(M, 'black_box("premier mot")', 'black_box("Premier Mot")')], None)],
 "chaîne partagée avec une statique": [(dans('static COMMUNE: &str = "commune"; let s: &str = std::hint::black_box("commune"); println!("{COMMUNE} {s}");'), None), ([(O, 'black_box("commune")', 'black_box("COMMUNE")')], None), ([(O, 'str = "commune"', 'str = "Commune"')], None)],
 "variable de fil de std, lue d'ailleurs": [([(M, "let v: Vec<u64>", "std::hint::black_box(&std::hash::RandomState::new()); let v: Vec<u64>")], None), (dans("std::hint::black_box(&std::hash::RandomState::new());"), "C")],
 "variable de fil neuve": [(dans("thread_local! { static AUTRE: Cell<u32> = const { Cell::new(3) }; } AUTRE.with(|c| c.set(c.get() + 1)); println!(\"{}\", AUTRE.with(|c| c.get()));"), "L"), ([(O, "x * 2 + 1", "x * 5 + 1")], "C")],
 "déroulement ajouté": [([(O, "{ x * 2 + 1 }", '{ let _g = Garde("calcule"); if x == 20 { deroule(9); } x * 2 + 1 }')], "C"), ([(O, 'let _g = Garde("calcule"); ', "")], "C")],
 "panique qui traverse plus de monde": [([(O, "casse(x) })", 'let _c = Garde("c"); let r = std::panic::catch_unwind(|| casse(x)); println!("{}", r.is_err()); casse(x + 1) })')], "C")],
 "message de panique": [([(O, "trop grand : {x}", "vraiment trop grand : {x} !")], "C"), ([(O, "x > 3", "x > 6")], "C")],
 "pointeurs de fonction": [([(O, "{ x * 2 + 1 }", '{ let mut y = x; for i in 0..3 { y += i; } println!("{y}"); y }')], "C"), ([(O, "{ x + 9 }", '{ let s = format!("{x} et {}", x + 1); s.len() as u64 }')], "C")],
 "match étendu": [([(O, '6 => "six"', '6 => "six", 7 => "sept", 8 => "huit", 9 => "neuf", 10 => "dix"')], "C")],
 "fils": [([(O, "(0..4u64)", "(0..6u64)"), (O, "calcule(i))", "calcule(i) + fil() as u64)")], "C")],
 "assembleur, crate faite par LLVM": [([("asm/src/lib.rs", "+ 1]\", out", "+ 2]\", out")], None), ([("asm/src/lib.rs", "+ 2]\", out", "+ 1]\", out")], None), ([(O, "x * 2 + 1", "x * 5 + 1")], "C")],
 "crate qui passe à LLVM et revient": [(dans('unsafe { std::arch::asm!("nop") };'), None), ([(O, 'unsafe { std::arch::asm!("nop") }; ', "")], None), ([(O, "x * 2 + 1", "x * 5 + 1")], "C")],
 "assembleur global ajouté": [([(O, FIN, 'std::arch::global_asm!(".globl de_asm", "de_asm: mov eax, 6", "ret");\nunsafe extern "C" { safe fn de_asm() -> u32; }\n' + FIN)] + dans('println!("{}", de_asm());'), "L")],
 "constructeur ajouté, retiré": [(aj('#[used]\n#[unsafe(link_section = ".init_array")]\nstatic SECOND: extern "C" fn() = au_depart;'), "L"), ([(O, '#[used]\n#[unsafe(link_section = ".init_array")]\nstatic SECOND: extern "C" fn() = au_depart;\n', "")], "L")],
 "constructeur, autre fonction": [([(O, "{ LANCES.fetch_add(1, Relaxed); }", "{ LANCES.fetch_add(3, Relaxed); }")], "C"), (aj('extern "C" fn second() { LANCES.fetch_add(10, Relaxed); }') + [(O, "fn() = au_depart;", "fn() = second;")], "L")],
 "liste de l'éditeur de liens": [([(M, "fn liste()", '#[used]\n#[unsafe(link_section = "liste")]\nstatic SUITE: u32 = 12;\nfn liste()')], "L"), ([(M, "ELEMENT: u32 = 11", "ELEMENT: u32 = 13")], "L"), ([(M, "calcule(20)", "calcule(22)")], "C")],
 "liste de l'éditeur de liens, chaîne citée": [([(M, '"premier mot"', '"Premier mot"')], "L"), ([(M, "calcule(20)", "calcule(22)")], "C")],
 "no_mangle, corps": [([(O, "u32 { 40 }", "u32 { 41 }")], "C")],
 "no_mangle ajouté, retiré": [(aj('#[unsafe(no_mangle)]\npub extern "C" fn autre_publique() -> u32 { 1 }'), "L"), ([(O, '#[unsafe(no_mangle)]\npub extern "C" fn autre_publique() -> u32 { 1 }\n', "")], "L")],
 "no_mangle retiré, attendu ailleurs": [([(O, "#[unsafe(no_mangle)]\npub extern", "pub extern")], "X"), ([(O, "// ajouts", '#[unsafe(no_mangle)]\npub extern "C" fn publique_() -> u32 { 1 }\n// ajouts'), (O, "\npub extern \"C\" fn publique()", "\n#[unsafe(no_mangle)]\npub extern \"C\" fn publique()")], None)],
 "symbole introuvable": [(dans('unsafe extern "C" { fn nulle_part() -> u32; } unsafe { nulle_part() };'), "X"), ([(O, 'unsafe extern "C" { fn nulle_part() -> u32; } unsafe { nulle_part() }; ', "")], None)],
 "fonction du système jamais utilisée": [(dans('unsafe extern "C" { fn getpgrp() -> i32; } println!("{}", unsafe { getpgrp() } > 0);'), "L"), ([(O, "x * 2 + 1", "x * 4 + 1")], "C")],
 "bibliothèque du système en plus": [(dans('#[link(name = "m")] unsafe extern "C" { fn cbrt(x: f64) -> f64; } println!("{}", unsafe { cbrt(27.0) });'), "L")],
 "std jamais utilisée": [(dans('println!("{:?} {:e}", "a b c".rsplitn(2, \' \').collect::<Vec<_>>(), 1.5f64); println!("{:?}", std::net::Ipv6Addr::LOCALHOST.segments());'), None)],
 "C, corps": [([(C, "return x * 2;", "return x * 3;")], "L"), ([(N, "x + 100", "x + 200")], "C")],
 # avec les vraies crates du registre, si elles sont là (hors ligne)
 "inventory": [([("outil/Cargo.toml", 'edition = "2024"', 'edition = "2024"\n[dependencies]\ninventory = "0.3"')] + aj('pub struct Greffon { pub nom: &\'static str, pub f: fn(u32) -> u32 }\ninventory::collect!(Greffon);\nfn plus(x: u32) -> u32 { x + 1 }\ninventory::submit! { Greffon { nom: "plus", f: plus } }')
   + dans('let mut l: Vec<_> = inventory::iter::<Greffon>.into_iter().map(|g| (g.nom, (g.f)(10))).collect(); l.sort(); println!("{l:?}");'), "L"), ([(O, "{ x + 1 }", "{ x + 2 + x / 5 }")], "C"),
   (aj('inventory::submit! { Greffon { nom: "fois", f: |x| x * 3 } }'), "L"), ([(O, "|x| x * 3", "|x| x * 4 + 1")], "C"), ([(O, 'inventory::submit! { Greffon { nom: "fois", f: |x| x * 4 + 1 } }\n', "")], "L"), ([(O, "x * 2 + 1", "x * 5 + 1")], "C")],
 "ctor": [([("outil/Cargo.toml", 'edition = "2024"', 'edition = "2024"\n[dependencies]\nctor = "0.4"')] + aj('#[ctor::ctor]\nunsafe fn avant() { LANCES.fetch_add(100, Relaxed); }'), "L"),
   ([(O, "fetch_add(100, Relaxed); }", "fetch_add(200, Relaxed); LANCES.fetch_add(7, Relaxed); }")], "C"), ([(O, "#[ctor::ctor]\nunsafe fn avant()", "#[allow(dead_code)]\nunsafe fn avant()")], "L"), ([(O, "x * 2 + 1", "x * 5 + 1")], "C")],
 "rien": [([(O, "x * 2 + 1", "x * 2 + 1")], None)],
 "aller et retour, dix fois": [([(O, "x * 2 + 1", 'x * 2 + 2 + "ab".len() as u64')], "C"), ([(O, 'x * 2 + 2 + "ab".len() as u64', "x * 2 + 1")], "C")] * 5,
}
class Projet:
    def __init__(s, nom):
        s.nom = nom
        s.d = tempfile.mkdtemp(prefix="essai-", dir=o.ou or R + "/target"); s.w = s.d + "/w"; shutil.copytree(ICI + "/modele", s.w); s.log = s.d + "/journal"
    def modifie(s, edits):
        for f, x, y in edits:
            t = open(f"{s.w}/{f}").read(); assert x in t, (f, x); open(f"{s.w}/{f}", "w").write(t.replace(x, y, 1))
    def cargo(s, *quoi, cible="ici", tue=None, **env):
        e = dict(ENV, CARGO_TARGET_DIR=f"{s.d}/{cible}", CARGO_RACCORD_LOG=s.log, **({} if o.sans_controle else {"RUSTC_RACCORD_CHECK": "1"}), **env); open(s.log, "w").close(); c = [f"{T}/cargo", *(quoi or ["build"]), *(["--message-format=short"] if "clean" not in quoi else [])]
        if tue is not None:
            p = subprocess.Popen(c, cwd=s.w, env=e, stdout=-3, stderr=-3, start_new_session=True)
            try: p.wait(tue)
            except subprocess.TimeoutExpired: pass
            try: os.killpg(p.pid, 9)
            except ProcessLookupError: pass
            p.wait(); return
        r = subprocess.run(c, cwd=s.w, env=e, capture_output=True, text=True); r.brut = r.stderr; r.stderr = re.sub(r" +Blocking.*\n| +Compiling.*\n", "", r.stderr); s.fait = open(s.log).read()
        if "internal compiler error" in r.stderr or "raccord: " in r.stderr or "panicked" in r.stderr: raise Exception("RACCORD FAUX OU PLANTÉ\n" + r.stderr[-1500:] + s.fait[-1500:])
        return r
    def lien(s, prog="petit"):
        """ce qui est arrivé au programme : C, L, ou rien"""
        l = [x for x in s.fait.splitlines() if x.startswith(prog + "\t") and x.split("\t")[1] in ("patched", "linked")]; return "C" if l and "\tpatched\t" in l[-1] else "L" if l else ""
    def net(s, t): return re.sub(r"0x[0-9a-f]+", "0x", re.sub(r"thread '(.*?)' \(\d+\)", r"thread '\1'", re.sub(r"process \d+|LWP \d+", "process", t.replace(s.d + "/ici", "/D").replace(s.d + "/froid", "/D"))))
    def sorties(s, cible):
        p = f"{s.d}/{cible}/debug/petit"; r = {}
        for t in ("0", "1", "full"): x = subprocess.run([p], capture_output=True, text=True, env={"RUST_BACKTRACE": t}); r["trace " + t] = s.net(f"{x.returncode}\n{x.stdout}\n{x.stderr}")
        if shutil.which("gdb"):
            c = ["gdb", "-nx", "-batch", "-iex", "set debuginfod enabled off"]
            for q in ("calcule", "deroule", "natif::double", "casse"): c += ["-ex", f"break {q if ':' in q else 'outil::' + q}"]
            x = subprocess.run([*c, "-ex", "run", *(["-ex", "bt", "-ex", "info symbol $pc", "-ex", "finish", "-ex", "continue"] * 5), "-ex", "info line outil::compte", p], capture_output=True, text=True, env={"HOME": s.d})
            r["gdb"] = "\n".join(re.sub(r" in section (\S+) of .*", r" in section \1", l) for l in s.net(x.stdout).splitlines() if not re.search("New Thread|exited|libthread|Switching", l))
        return r
    def compare(s):
        shutil.rmtree(s.d + "/froid", ignore_errors=True); fait = s.fait; r = s.cargo(cible="froid", CARGO_RACCORD="0"); s.fait = fait
        if r.returncode: return ["à froid, ça ne se construit pas : " + r.stderr[-600:]]
        x, y = s.sorties("ici"), s.sorties("froid"); pb = []
        if s.nom in AUTRE_MOTEUR: x = {"trace 0": x["trace 0"]}
        for k in x:
            if x[k] != y[k]: pb.append(f"{k} différent :\n" + "\n".join(f"      {p}\n      {q}  <- à froid" for p, q in zip(x[k].splitlines(), y[k].splitlines()) if p != q)[:900])
        for x in ("--debug-dump=info", "--debug-dump=frames", "--debug-dump=decodedline", "-aW"):
            m = subprocess.run(["readelf", x, f"{s.d}/ici/debug/petit"], capture_output=True, text=True).stderr.strip()
            if m: pb.append(f"readelf {x} : {m[:300]}")
        return pb
def cas(nom):
    s = Projet(nom); pb = []; vus = ""
    try:
        for x in ("inventory", "ctor"):
            if nom == x and not __import__("glob").glob(os.path.expanduser(f"~/.cargo/registry/cache/*/{x}-0*.crate")): return nom, "(crate absente)", []
        r = s.cargo(); assert r.returncode == 0, r.stderr; assert s.lien() == "L", s.fait
        for i, (edits, attendu) in enumerate(CAS[nom]):
            s.modifie(edits); r = s.cargo(); l = "X" if r.returncode else s.lien(); vus += l or "-"
            if attendu and l != attendu and (not o.libre or "X" in (l, attendu)): pb.append(f"étape {i} : {l} au lieu de {attendu} : {s.fait[-400:]}{r.stderr[-300:] if r.returncode else ''}")
            if l == "X":
                f = s.cargo(cible="froid", CARGO_RACCORD="0"); m = lambda t: re.sub(r"\S*(rustc\w{6}|/D/)\S*|\.\w+\.rcgu|\S*/(ici|froid)/\S*", "_", s.net(t))
                if m(r.stderr) != m(f.stderr): pb.append(f"étape {i} : autre message d'erreur\n{r.stderr[-900:]}\n--- à froid\n{f.stderr[-900:]}")
            else:
                fait = s.fait; r = s.cargo("build", "-v"); s.fait = fait
                if "Compiling" in r.brut or "Running" in r.brut: pb.append(f"étape {i} : un build de plus refait quelque chose\n{r.brut[-600:]}")
                pb += [f"étape {i} : {p}" for p in s.compare()]
        return nom, vus, pb
    except Exception as e: return nom, vus, pb + [f"{type(e).__name__} : {e}"]
    finally: o.garde or shutil.rmtree(s.d, ignore_errors=True)
T_ = {}
def tordu(f): T_[f.__doc__] = f; return f
def ligne1(s, p=None): return subprocess.run([p or f"{s.d}/ici/debug/petit"], capture_output=True, text=True).stdout.split(" ")[0]
def mult(s, k): t = open(f"{s.w}/{O}").read(); open(f"{s.w}/{O}", "w").write(re.sub(r"\{ x \* \d+ \+ 1 \}", f"{{ x * {k} + 1 }}", t))
def etape(s, k, attendu, **e):
    attendu = None if o.libre else attendu
    mult(s, k); r = s.cargo(**e); assert r.returncode == 0, r.stderr; assert attendu in (None, s.lien()), f"{s.lien()} au lieu de {attendu} : {s.fait}"; x = ligne1(s); assert x == str(20 * k + 1), f"{x} au lieu de {20 * k + 1}"
@tordu
def _(s):
    "programme en cours d'exécution"
    p = subprocess.Popen([f"{s.d}/ici/debug/petit", "dort"], stdout=-1, text=True); time.sleep(.3); etape(s, 5, "C"); assert p.communicate()[0] == "encore 3\n"; etape(s, 6, "C")
@tordu
def _(s):
    "build tué à différents moments"
    k = 5; n = 0
    for t in [x / 100 for x in range(8, 60, 4)]:
        mult(s, k); s.cargo(tue=t); x = ligne1(s); n += x == str(20 * k + 1); assert x in (str(20 * k + 1), str(20 * (k - 1) + 1), s.avant), f"après un build tué à {t} s, le programme dit {x!r}"; s.avant = x
        if k % 3 == 0: etape(s, k, None); s.avant = ligne1(s)
        k += 1
@tordu
def _(s):
    "programme touché par un autre outil"
    p = f"{s.d}/ici/debug/petit"; subprocess.run(["objcopy", "--remove-section", ".comment", p, s.d + "/t"], check=True); open(p, "wb").write(open(s.d + "/t", "rb").read()); etape(s, 5, "L"); etape(s, 6, "C")
@tordu
def _(s):
    "programme effacé, puis tout ce qui y mène"
    p = f"{s.d}/ici/debug/petit"; os.remove(p); s.cargo(); assert ligne1(s) == "41"; os.remove(p); etape(s, 5, "C"); subprocess.run(f"rm -f {p} {s.d}/ici/debug/build/petit/*/out/petit", shell=True); etape(s, 6, "C")
@tordu
def _(s):
    "programme déplacé ou lié ailleurs"
    p = f"{s.d}/ici/debug/petit"; os.link(p, s.d + "/garde"); etape(s, 5, "C"); assert ligne1(s, s.d + "/garde") == "41"; os.rename(p, s.d + "/parti"); etape(s, 6, "C"); assert ligne1(s, s.d + "/parti") == "101"
@tordu
def _(s):
    "programme corrigé, copié et dépouillé"
    etape(s, 5, "C"); etape(s, 6, "C"); p = f"{s.d}/ici/debug/petit"; dit = lambda q: subprocess.run([q], capture_output=True, text=True, env={"RUST_BACKTRACE": "0"})
    for i, c in enumerate((["cp"], ["strip", "-o"], ["strip", "--strip-debug", "-o"], ["objcopy", "--compress-debug-sections=zlib"], ["objcopy", "--only-section=.text"])):
        q = f"{s.d}/copie{i}"; subprocess.run([*c, q, p] if "-o" in c else [*c, p, q], check=True, capture_output=True)
        if i < 4: assert s.net(dit(q).stdout) == s.net(dit(p).stdout), c
    r = subprocess.run(["nm", "-C", p], capture_output=True, text=True); assert r.returncode == 0 and not r.stderr and r.stdout.count(" outil::calcule") >= 1, r.stderr
@tordu
def _(s):
    "coupé, puis remis"
    etape(s, 5, "C"); r = s.cargo(CARGO_RACCORD="0"); assert s.lien() == "", s.fait; b = open(f"{s.d}/ici/debug/petit", "rb").read(); assert b"raccord_space" not in b, "encore de la place"; r = s.cargo(CARGO_RACCORD="0"); assert "Compiling" not in r.stderr
    s.cargo(cible="froid", CARGO_RACCORD="0"); assert ligne1(s) == "101"; etape(s, 6, "L"); etape(s, 7, "C")
@tordu
def _(s):
    "cargo clean l'oublie"
    s.cargo("clean", "-p", "petit"); assert not subprocess.run(f"find {s.d}/ici -name '*raccord*'", shell=True, capture_output=True, text=True).stdout; etape(s, 5, "L"); etape(s, 6, "C")
@tordu
def _(s):
    "version à publier sans rien de plus"
    r = s.cargo("build", "--release"); assert r.returncode == 0; assert b"raccord_space" not in open(f"{s.d}/ici/release/petit", "rb").read(); assert not subprocess.run(f"find {s.d}/ici/release -name '*raccord*'", shell=True, capture_output=True, text=True).stdout
@tordu
def _(s):
    "essais du projet"
    r = s.cargo("test", "--no-run"); assert r.returncode == 0, r.stderr; mult(s, 4); r = s.cargo("test"); assert "FAILED" not in r.stdout and "2 passed" in r.stdout, r.stdout; assert "\tpatched\t" in "\n".join(l for l in s.fait.splitlines() if l.startswith("integration-")), s.fait
@tordu
def _(s):
    "avertissement de l'éditeur de liens répété"
    j = s.d + "/cc"; open(j, "w").write(f'#!/bin/sh\necho "ld: warning: je me plains" >&2\nexec {o.linker} "$@"\n'); os.chmod(j, 0o755); v = "CARGO_TARGET_X86_64_UNKNOWN_LINUX_GNU_LINKER"; e = {v: j}; garde = ENV[v] if v in ENV else None
    def lance(): 
        env = dict(ENV, CARGO_TARGET_DIR=s.d + "/ici", CARGO_RACCORD_LOG=s.log, **{v: j}); open(s.log, "w").close(); r = subprocess.run([f"{T}/cargo", "build", "--config", "lints.rust.linker_messages='warn'"], cwd=s.w, env=env, capture_output=True, text=True); s.fait = open(s.log).read(); return r.stderr[r.stderr.index("Compiling petit"):].count("je me plains")
    t = open(s.w + "/" + M).read(); open(s.w + "/" + M, "w").write("#![warn(linker_messages)]\n" + t); x = lance(); assert s.lien() == "L"; mult(s, 5); y = lance(); assert s.lien() == "C", s.fait; assert x == y > 0, (x, y)
@tordu
def _(s):
    "éditeur de liens qui refuse la réserve"
    j = s.d + "/cc"; open(j, "w").write(f'#!/bin/sh\ncase "$*" in *raccord.o*) echo "je ne veux pas de raccord.o" >&2; exit 1;; esac\nexec {o.linker} "$@"\n'); os.chmod(j, 0o755); v = "CARGO_TARGET_X86_64_UNKNOWN_LINUX_GNU_LINKER"
    r = subprocess.run([f"{T}/cargo", "build"], cwd=s.w, env=dict(ENV, CARGO_TARGET_DIR=s.d + "/ici", CARGO_RACCORD_LOG=s.log, **{v: j}), capture_output=True, text=True); assert r.returncode == 0 and "raccord.o" not in r.stderr, r.stderr; assert ligne1(s) == "41"
PROFILS = [({"DEBUG": "0"}, "", "C"), ({"DEBUG": "line-tables-only"}, "", "C"), ({"DEBUG": "1"}, "", "C"), ({"STRIP": "debuginfo"}, "", "C"), ({"STRIP": "symbols"}, "", "L"), ({"PANIC": "abort"}, "", "C"), ({"CODEGEN_UNITS": "1"}, "", "C"), ({"OPT_LEVEL": "1"}, "", "L"),
  ({"SPLIT_DEBUGINFO": "unpacked"}, "", "L"), ({"SPLIT_DEBUGINFO": "packed"}, "", "L"), ({"OVERFLOW_CHECKS": "false", "DEBUG_ASSERTIONS": "false"}, "", "C"), ({"LTO": "off"}, "", "C"), ({"INCREMENTAL": "false"}, "", ""), ({}, "-Ctarget-cpu=native", None), ({}, "-Cforce-frame-pointers=yes", "C"),
  ({}, "-Cdwarf-version=5", None), ({}, "-Cprefer-dynamic", None), ({}, "-Crelocation-model=static", "L"), ({}, "-Clink-dead-code", "L"), ({}, "-Csymbol-mangling-version=v0", "C"), ({}, "-Clink-arg=-rdynamic", None), ({}, "-Clink-arg=-Wl,--build-id=none", None), ({}, "-Clink-arg=-Wl,-z,separate-code", None),
  ({}, "-Clink-arg=-Wl,--compress-debug-sections=zlib", None), ({}, "-Clink-arg=-Wl,--threads=2", "C"), ({}, "-Ctarget-feature=+crt-static", "L"), ({}, "-Clink-arg=-Wl,--icf=all", None), ({}, "-Clink-arg=-Wl,-O2", None), ({}, "-Crpath", None)]
def profil(i):
    def f(s):
        e, d, attendu = PROFILS[i]; e = {**{"CARGO_PROFILE_DEV_" + k: v for k, v in e.items()}, "RUSTFLAGS": ENV["RUSTFLAGS"] + " " + d}; dyn = {"LD_LIBRARY_PATH": ":".join(__import__("glob").glob(f"{R}/tc/{o.chaine}/lib/rustlib/x86_64-unknown-linux-gnu/lib"))} if "dynamic" in d else {}; f = open
        for k in (5, 6, 7):
            mult(s, k); r = s.cargo(**e); assert r.returncode == 0, r.stderr; assert k == 5 or o.libre or attendu in (None, s.lien()), f"{s.lien()} au lieu de {attendu} : {s.fait}"; l = s.lien(); x = subprocess.run([f"{s.d}/ici/debug/petit"], capture_output=True, text=True, env=dyn).stdout.split(" ")[0]; assert x == str(20 * k + 1), (x, k)
        return l
    f.__doc__ = f"options {' '.join([k.lower().replace('_', '-') + '=' + v for k, v in PROFILS[i][0].items()] + [PROFILS[i][1]]).strip()}"; return f
for i in range(len(PROFILS)): tordu(profil(i))
@tordu
def _(s):
    "C fait hors de Cargo, réécrit sur place"
    x = s.w + "/ext"; os.mkdir(x); open(s.w + "/build.rs", "w").write('fn main() { let d = format!("{}/ext", std::env::var("CARGO_MANIFEST_DIR").unwrap()); println!("cargo::rerun-if-changed=ext/a.o\\ncargo::rerun-if-changed=ext/libextb.a\\ncargo::rerun-if-changed=ext/libextc.so\\ncargo::rustc-link-arg={d}/a.o\\ncargo::rustc-link-search=native={d}\\ncargo::rustc-link-lib=extb\\ncargo::rustc-link-lib=extc\\ncargo::rustc-link-arg=-Wl,-rpath,{d}"); }\n')
    def c(n, v):
        f = f"{x}/{n}"; open(s.d + "/x.c", "w").write(f"int ext_{n}(void) {{ return {v}; }}\n"); t = s.d + ("/x.so" if n == "c" else "/x.o"); subprocess.run(["cc", "-O1", "-fPIC", *(["-shared"] if n == "c" else ["-c"]), s.d + "/x.c", "-o", t], check=True); but = x + {"a": "/a.o", "b": "/libextb.a", "c": "/libextc.so"}[n]
        if n == "b": subprocess.run(["rm", "-f", s.d + "/x.a"]); subprocess.run(["ar", "crs", s.d + "/x.a", t], check=True); t = s.d + "/x.a"
        open(but, "wb").write(open(t, "rb").read())  # le même fichier, avec un autre contenu : le dossier ne change pas de date
    for n in "abc": c(n, 1)
    t = open(s.w + "/" + M).read(); open(s.w + "/" + M, "w").write(t.replace("let v: Vec<u64>", 'unsafe extern "C" { safe fn ext_a() -> i32; safe fn ext_b() -> i32; safe fn ext_c() -> i32; } println!("ext {} {} {}", ext_a(), ext_b(), ext_c()); let v: Vec<u64>', 1)); attendu = {"a": 1, "b": 1, "c": 1}
    def verifie(l): r = s.cargo(); assert r.returncode == 0, r.stderr; assert o.libre or s.lien() == l, f"{s.lien()} au lieu de {l} : {s.fait}"; y = subprocess.run([f"{s.d}/ici/debug/petit"], capture_output=True, text=True).stdout; assert "ext {a} {b} {c}\n".format(**attendu) in y, (attendu, y[:300])
    verifie("L"); mult(s, 5); verifie("C")
    for n in "abcab": attendu[n] += 1; c(n, attendu[n]); verifie("L"); mult(s, 5 + sum(attendu.values())); verifie("C")
@tordu
def _(s):
    "assembleur dans une fonction générique, ajouté puis retiré"
    # le rustc qui assemble héritait des variables de Cargo, et disait à la place du programme qu'il ne se sert de rien : une fois sur dix, le programme n'était pas recompilé après
    t = open(f"{s.w}/{O}").read() + "pub fn partout<T: std::fmt::Debug>(t: T) -> String { /* ici */ format!(\"{t:?}\") }\n"; m = open(f"{s.w}/{M}").read(); open(f"{s.w}/{M}", "w").write(m.replace("let v: Vec<u64>", "outil::partout(3u8); let v: Vec<u64>", 1)); open(f"{s.w}/{O}", "w").write(t); r = s.cargo(); assert r.returncode == 0, r.stderr
    for i in range(12):
        for x in (f'if std::hint::black_box(false) {{ unsafe {{ std::arch::asm!("nop") }}; println!("marque{i:03}"); }}', ""):
            open(f"{s.w}/{O}", "w").write(t.replace("/* ici */", x)); r = s.cargo(CARGO_RACCORD="0"); assert r.returncode == 0, r.stderr[-1500:]; b = open(f"{s.d}/ici/debug/petit", "rb").read(); assert (f"marque{i:03}".encode() in b) == bool(x), f"tour {i} : le programme n'est pas celui des sources ({x[:20]!r})"
@tordu
def _(s):
    "fonction disparue dont un objet se sert encore"
    # ce que Cargo ne doit jamais demander : relier sans recompiler alors que la bibliothèque n'a plus une fonction générique partagée. L'éditeur de liens refuserait
    d = s.d + "/seul"; os.mkdir(d); a = "pub fn g<T: std::fmt::Debug>(t: T) -> String { format!(\"%s{t:?}\") }\npub fn sert() -> String { %s }\n"; e = {**ENV, "RUSTC_RACCORD_ALL": d + "/etats", "CARGO_RACCORD_LOG": s.log}; e.pop("RUSTC_RACCORD_CHECK", None); open(d + "/b.rs", "w").write("fn main() { println!(\"{} {}\", a::g(1u8), a::sert()); }\n")
    def rustc(*x, **v): return subprocess.run([f"{T}/rustc", "--edition=2024", "-g", "-Cembed-bitcode=no", "-Clinker=" + o.linker, "-Clinker-features=-lld", *x], cwd=d, env={**e, **v}, capture_output=True, text=True)
    lib = lambda: rustc("a.rs", "--crate-type=lib", "-Cincremental=ia"); prog = lambda **v: rustc("b.rs", "-Cincremental=ib", "--extern", "a=liba.rlib", **v)
    open(d + "/a.rs", "w").write(a % ("un ", "g(1u8) + \".\"")); r = lib(); assert not r.returncode, r.stderr; r = prog(RUSTC_KEEP_FOR_LINK=d + "/garde"); assert not r.returncode, r.stderr
    open(d + "/a.rs", "w").write(a % ("un ", "g(1u8) + \"!\"")); lib(); open(s.log, "w").close(); r = prog(RUSTC_LINK_AGAIN=d + "/garde"); assert not r.returncode and (o.libre or "\tpatched\t" in open(s.log).read()), r.stderr + open(s.log).read(); assert subprocess.run([d + "/b"], capture_output=True, text=True).stdout == "un 1 un 1!\n"
    open(d + "/a.rs", "w").write(a % ("deux ", "String::new() + \"!\"")); lib(); r = prog(RUSTC_LINK_AGAIN=d + "/garde"); assert r.returncode and "undefined" in r.stderr, f"lié quand même : {open(s.log).read()}"
def tordre(nom):
    s = Projet(nom); s.avant = "41"
    try: r = s.cargo(); assert r.returncode == 0, r.stderr; return nom, T_[nom](s) or "", []
    except Exception as e: return nom, "", [f"{type(e).__name__} : {e}"]
    finally: o.garde or shutil.rmtree(s.d, ignore_errors=True)
mauvais = corriges = relies = 0
with cf.ThreadPoolExecutor(o.j) as ex:
    f = {ex.submit(cas, n): n for n in CAS if o.k in n} | {ex.submit(tordre, n): n for n in T_ if o.k in n}
    for x in cf.as_completed(f):
        nom, vus, pb = x.result(); corriges += vus.count("C"); relies += vus.count("L"); mauvais += bool(pb); print(f"{'ÉCHEC' if pb else 'ok':6}{nom:44} {vus}", flush=True)
        for p in pb: print("    " + p.replace("\n", "\n    ")[:o.long], flush=True)
print(f"{len(f)} cas, {mauvais} en échec ; {corriges} programmes corrigés, {relies} reliés en entier"); sys.exit(bool(mauvais))
