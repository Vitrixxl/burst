#!/usr/bin/env python3
"""hasard.py <chaîne> <dossier du projet> <motif des .rs> [-n N] [-t secondes] [-g graine] [--doux] [--ou dossier] [-- args cargo] : modifications tirées au hasard dans un vrai projet, l'une
après l'autre, sans jamais repartir de zéro. rustc compare chaque programme corrigé, octet par octet et adresse par adresse, à celui que ferait l'éditeur de liens
(RUSTC_RACCORD_CHECK) et échoue au premier écart. `--doux` : seulement ce qui se corrige, pour voir la réserve se remplir. Le projet doit être une copie : il est remis en état à la fin."""
import argparse, collections, glob, mmap, os, random, re, subprocess, sys, time
i = sys.argv.index("--") if "--" in sys.argv else len(sys.argv); plus = sys.argv[i+1:] or ["build"]
a = argparse.ArgumentParser(); a.add_argument("chaine"); a.add_argument("projet"); a.add_argument("motif"); a.add_argument("-n", type=int, default=500); a.add_argument("-t", type=float, default=55); a.add_argument("-g", type=int, default=1); a.add_argument("--doux", action="store_true"); a.add_argument("--ou", required=True); a.add_argument("-j", default="5")
o = a.parse_args(sys.argv[1:i]); R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); T = f"{R}/tc/{o.chaine}/bin"; r = random.Random(o.g); LOG = f"{o.ou}/journal"; os.makedirs(o.ou, exist_ok=True)
env = {k: v for k, v in os.environ.items() if not k.startswith(("CARGO", "RUST"))}
env.update(RUSTC=f"{T}/rustc", CARGO_BUILD_RUSTC_WRAPPER="", CARGO_NET_OFFLINE="true", CARGO_TERM_COLOR="never", CARGO_MAGASIN="0", CARGO_SEMIS="0", CARGO_BUILD_JOBS=o.j, RUSTFLAGS="-Clinker-features=-lld -Awarnings", CARGO_TARGET_DIR=o.ou + "/cible",
  CARGO_TARGET_X86_64_UNKNOWN_LINUX_GNU_LINKER=os.path.expanduser("~/.cargo/cc-rapide"), CARGO_RACCORD_LOG=LOG, **({"CARGO_RACCORD": "0"} if "SANS" in os.environ else {"RUSTC_RACCORD_CHECK": "1"}))
F = sorted(f for f in glob.glob(f"{o.projet}/{o.motif}", recursive=True) if "test" not in f and "/bin/" not in f and "/target/" not in f and "build.rs" not in f); orig = {f: open(f).read() for f in F}
FN = re.compile(r"\n *(?:pub(?:\([a-z]+\))? )?(?:async )?(?:unsafe )?fn \w+[^\n;{]*\{\n"); J = "if std::hint::black_box(false) { %s }"; ST = "std::sync::atomic::"
def corps(k):
    """ce qu'on met au début d'une fonction ; {k} distingue les ajouts"""
    v = r.randrange(1, 60)
    return {
     "constante": f"std::hint::black_box({k}u64);",
     "affiche": J % f'eprintln!("essai {k} {{}} {{:?}}", {k}u32, [{k % 200}u8; 3]);',
     "panique": J % f'let v: Vec<u32> = Vec::new(); std::hint::black_box(v.get({v}).expect("rien {k}"));',
     "table": J % f'let mut m = std::collections::BTreeMap::<(u16, i8), [u32; {v}]>::new(); m.insert(({k % 60000}, 3), [{k % 1000}; {v}]); eprintln!("{{:?}} {{}}", m, m.len());',
     "fil": J % f'std::thread::spawn(move || {{ std::hint::black_box({k}u64) }}).join().unwrap();',
     "statique": f'static S{k}: {ST}AtomicU32 = {ST}AtomicU32::new({k % 5}); S{k}.fetch_add(1, {ST}Ordering::Relaxed);',
     "statique à zéro": f'static Z{k}: [{ST}AtomicU8; {v}] = [const {{ {ST}AtomicU8::new(0) }}; {v}]; Z{k}[{v - 1}].store(1, {ST}Ordering::Relaxed);',
     "statique avec adresses": f'static P{k}: std::sync::Mutex<&str> = std::sync::Mutex::new("p{k}"); std::hint::black_box(P{k}.lock().map(|x| x.len()).ok());',
     "table fixe": f'static T{k}: [&str; 3] = ["a{k}", "b{k}", "c"]; std::hint::black_box(T{k}[std::hint::black_box({k % 3})]);',
     "constante composée": f'const C{k}: &[(&str, &[u32])] = &[("a", &[{k}, 2]), ("bb{k}", &[{", ".join(str(x) for x in range(v))}])]; std::hint::black_box(C{k}[std::hint::black_box(1)].1.len());',
     "variable de fil": f'thread_local! {{ static L{k}: std::cell::Cell<u32> = const {{ std::cell::Cell::new({v}) }}; }} L{k}.with(|c| c.set(c.get() + 1));',
     "objet": J % f'trait D{k} {{ fn dit(&self) -> u32; fn deux(&self) -> u32 {{ self.dit() * 2 }} }} struct X{k}(u32); impl D{k} for X{k} {{ fn dit(&self) -> u32 {{ self.0 + {v} }} }} impl Drop for X{k} {{ fn drop(&mut self) {{ eprintln!("fin {k}"); }} }} let b: Box<dyn D{k}> = Box::new(X{k}(1)); std::hint::black_box(b.deux());',
     "fonction": J % f'#[inline(never)] fn f{k}(x: u64, s: &str) -> Option<String> {{ if x > {v} {{ return None; }} Some(format!("{{x}} {{s}} {k}")) }} std::hint::black_box(f{k}({k}, "z").is_some());',
     "générique": J % f'fn g{k}<T: std::fmt::Debug + Clone + PartialEq>(t: T) -> bool {{ let v = vec![t.clone(), t]; eprintln!("{{v:?}}"); v[0] == v[1] }} g{k}({v}u8); g{k}(Some("x{k}")); g{k}([1.5f32; {v}]);',
     "panique rattrapée": J % f'struct G{k}(u8); impl Drop for G{k} {{ fn drop(&mut self) {{ eprintln!("g{k}"); }} }} let r = std::panic::catch_unwind(|| {{ let _a = G{k}(1); let v: Vec<u8> = Vec::new(); v[std::hint::black_box({v})] }}); std::hint::black_box(r.is_err());',
     "pointeur de fonction": J % f'fn h{k}(x: u32) -> u32 {{ x ^ {v} }} static H{k}: [fn(u32) -> u32; 2] = [h{k}, u32::swap_bytes]; let f: fn(u32) -> u32 = h{k}; std::hint::black_box(H{k}[0](1) == f(1));',
     "match": J % (f'let s = match std::hint::black_box({v}u32) {{ ' + ", ".join(f'{x} => "m{x}"' for x in range(v)) + f', _ => "rien {k}" }}; std::hint::black_box(s);'),
     "itérateurs": J % f'let v: std::collections::HashMap<String, usize> = (0..{v}usize).filter(|x| x % 3 != 1).map(|x| (format!("{{x}}-{k}"), x)).collect(); let mut w: Vec<_> = v.into_iter().collect(); w.sort_by(|a, b| b.1.cmp(&a.1)); std::hint::black_box(w);',
     "flottants": J % f'let x = std::hint::black_box({k}.5f64); std::hint::black_box((x.sqrt() * {v}.25, x as f32, x as i128, (x as u128) << {v}));',
     "assembleur": J % f'unsafe {{ std::arch::asm!("nop", "/* {k} */") }};',
     "no_mangle": J % f'#[unsafe(no_mangle)] extern "C" fn nm{k}(x: i32) -> i32 {{ x + {v} }} std::hint::black_box(nm{k}(1));',
     "constructeur": f'#[used] #[unsafe(link_section = ".init_array")] static I{k}: extern "C" fn() = {{ extern "C" fn f() {{ std::hint::black_box({k}); }} f }};',
     "C du système": J % ('unsafe extern "C" { fn %s() -> i32; } std::hint::black_box(unsafe { %s() });' % ((r.choice(["getppid", "getpgrp", "getuid", "sched_yield"]),) * 2)),
     "std peu connue": J % r.choice(['eprintln!("{:?}", std::fs::read_link("/x"));', 'eprintln!("{:?}", "a b".split_whitespace().rev().collect::<Vec<_>>());', 'eprintln!("{:e}", 1.5f64);', 'std::hint::black_box(std::net::Ipv4Addr::LOCALHOST.to_ipv6_mapped().to_string());', 'eprintln!("{:?}", std::process::Command::new("x").env_clear().status());']),
    }
DURS = {"variable de fil", "no_mangle", "constructeur", "C du système", "std peu connue", "statique avec adresses", "assembleur"}
etat = dict(orig); ajouts = []; B = collections.Counter(); refus = collections.Counter(); par = collections.defaultdict(collections.Counter); ms = []; t0 = time.time(); faits = 0; suite = record = 0; code = 0
def build():
    open(LOG, "w").close(); c = subprocess.run(["nice", "-n", "19", "taskset", "-c", os.environ.get("CPUS", "0-4"), f"{T}/cargo", *plus], cwd=o.projet, env=env, capture_output=True, text=True); return c.returncode, c.stderr, open(LOG).read()
try:
    c, e, l = build(); assert c == 0, e[-2500:]; k = o.g * 10000
    while faits < o.n and time.time() - t0 < o.t:
        k += r.randrange(1, 9); f = r.choice(F); s = etat[f]; llvm = [a for a in ajouts if a[2] == "assembleur"]; possibles = [x for x in corps(k) if not (o.doux and x in DURS)]; quoi = r.choice([*possibles, "ligne", "ôte un ajout", "ôte un ajout", "ôte un ajout", "change un ajout", "change un ajout", "remet tout le fichier"])
        if llvm: quoi = "ôte un ajout"  # `asm!` fait passer toute la crate à LLVM, dont les objets sont toujours reliés en entier : pas plus d'une étape
        if quoi == "ligne": t = "// une ligne\n" * r.randrange(1, 4) + s if not s.startswith(("//!", "#!")) else None
        elif quoi in ("ôte un ajout", "change un ajout"):
            if not ajouts: continue
            f, x, q = a_ = r.choice(llvm or ajouts); s = etat[f]
            if x not in s: ajouts.remove(a_); continue
            if quoi == "ôte un ajout": t = s.replace(x, "", 1); quoi += " (" + q + ")"; ajouts.remove(a_)
            else:
                y = re.sub(r"(?<![\w.])\d+(?![\w.])", lambda m: str(int(m.group()) + 1) if int(m.group()) < 50 else m.group(), x, count=1) if r.random() < .5 else x.replace('"', '"é', 2) if '"é' not in x else x.replace('"é', '"', 2)
                if y == x: continue
                t = s.replace(x, y, 1); quoi += " (" + q + ")"; ajouts[ajouts.index(a_)] = (f, y, q)
        elif quoi == "remet tout le fichier": f = r.choice([x for x in F if etat[x] != orig[x]] or [None]); t = orig[f] if f else None
        else:
            m = [x for x in FN.finditer(s) if "const fn" not in x.group()]
            if not m: continue
            m = r.choice(m); x = corps(k)[quoi] + "\n"; t = s[:m.end()] + x + s[m.end():]; ajouts.append((f, x, quoi))
        if t is None: continue
        if os.environ.get("AVANT") == str(faits): subprocess.run(["cp", "-a", "--reflink=auto", o.ou + "/cible", o.ou + "/avant"]); subprocess.run(["cp", "-a", o.projet, o.ou + "/projet-avant"]); open(o.ou + "/modif", "w").write(f + "\n" + t)
        open(f, "w").write(t); c, e, l = build()
        if "TRACE" in os.environ: open(f"{o.ou}/trace-{faits:03}", "w").write(f"{quoi} {f} {c}\n{l}\n{e}")
        if c:
            if "raccord: " in e or "internal compiler" in e or "panicked" in e or "linking with" in e: print("ÉCART OU PLANTAGE", quoi, f, "\n" + e[-3000:], l[-1500:], flush=True); code = 1; break
            B["ne compile pas"] += 1; open(f, "w").write(etat[f]); os.environ.get("BAVARD") and print("  refusé par rustc :", quoi, [x for x in e.splitlines() if x.startswith("error")][:1]); continue
        # ce qui a été retiré ne doit plus être nulle part dans les programmes que fait l'éditeur de liens : sinon un objet n'a pas été recompilé
        numeros = lambda x: set(re.findall(r"\d{6,}", x)); partis = numeros(etat[f]) - numeros(t)
        for u in glob.glob(o.ou + "/cible/debug/build/*/*/fingerprint/raccord-*/usual") if partis else []:
            with open(u, "rb") as b, mmap.mmap(b.fileno(), 0, access=mmap.ACCESS_READ) as b: restes = [n for n in partis if b.find(n.encode()) >= 0]
            if restes: print("ANCIENNE VERSION ENCORE LÀ : ÉCART", quoi, f, u, restes, flush=True); code = 1
            B["programmes sans reste"] += not restes
        if code: break
        etat[f] = t; faits += 1; L = [x.split("\t") for x in l.splitlines() if "\t" in x and not x.startswith(" ")]; co = [x for x in L if x[1] == "patched"]; pl = [x for x in L if x[1] == "linked"]; me = [x for x in L if x[1] == "same"]
        assert len(me) == len(co) + len(pl), ("des programmes pas comparés", l); g = re.sub(r" \(.*", "", quoi); par[quoi if "ajout" not in quoi else g]["c"] += len(co); par[quoi if "ajout" not in quoi else g]["l"] += len(pl)
        B["corrigés"] += len(co); B["reliés"] += len(pl); B["comparés"] += len(me); ms += [float(x[2].split()[0]) for x in co]; suite = 0 if pl else suite + 1; record = max(record, suite); B["modifications toutes corrigées"] += bool(co) and not pl
        if r.random() < .15:
            c, e, l = build(); B["builds de plus"] += 1
            if c or l.strip() or "Compiling" in e: print("UN BUILD DE PLUS REFAIT QUELQUE CHOSE", quoi, e[-800:], l[-500:], flush=True); code = 1; break
        for x in pl: refus[re.sub(r"_R\w+|_ZN\w+", "…", x[2])[:110]] += 1
finally:
    if code and "TRACE" in os.environ: subprocess.run(["cp", "-a", o.projet, o.ou + "/projet"])
    for f, s in orig.items():
        if open(f).read() != s: open(f, "w").write(s)
print(f"graine {o.g} : {faits} modifications en {time.time() - t0:.0f} s, {dict(B)}, plus longue suite sans lien complet : {record} ; correction médiane {sorted(ms)[len(ms)//2] if ms else 0} ms")
print("   " + " ; ".join(f"{q} {v['c']}/{v['c'] + v['l']}" for q, v in sorted(par.items())))
for x, y in refus.most_common(12): print(f"   {y} × {x}")
sys.exit(code)
