#!/usr/bin/env python3
"""partagees.py <chaîne> [-n étapes] [-j projets] [-g graine] [--raccord] [--ou dossier] : des fonctions génériques qui passent d'une crate à l'autre. Trois bibliothèques et deux programmes se servent, ou non,
des mêmes instances de `core` et de la première crate ; à chaque étape, quelques usages changent, parfois avec une erreur, parfois le build est tué. Un build sans erreur doit donner le bon résultat :
si un objet pas recompilé cherche une instance que sa bibliothèque n'a plus, l'éditeur de liens échoue."""
import argparse, concurrent.futures as cf, os, random, shutil, subprocess, sys, tempfile, time
a = argparse.ArgumentParser(); a.add_argument("chaine"); a.add_argument("-n", type=int, default=150); a.add_argument("-j", type=int, default=3); a.add_argument("-g", type=int, default=1); a.add_argument("--raccord", action="store_true"); a.add_argument("--ou"); a.add_argument("--garde", action="store_true"); o = a.parse_args()
R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); T = f"{R}/tc/{o.chaine}/bin"; CRATES = {"bas": [], "milieu": ["bas"], "cote": ["bas"], "haut": ["milieu", "cote", "bas"], "prog": ["haut", "milieu", "bas"], "autre": ["haut", "cote", "bas"]}
TYPES = ["bool", "u8", "u16", "i32", "(u8, bool)"]; VAL = {"bool": "true", "u8": "3u8", "u16": "4u16", "i32": "-5i32", "(u8, bool)": "(6u8, false)"}; DIT = {"bool": "true", "u8": "3", "u16": "4", "i32": "-5", "(u8, bool)": "(6, false)"}
def source(c, e, texte):
    u = e[c]; corps = "".join({"g": f"r += &bas::g::<{t}>({VAL[t]});" if c != "bas" else f"r += &g::<{t}>({VAL[t]});", "b": f"r += &format!(\"{{:?}}\", std::hint::black_box::<{t}>({VAL[t]}));", "v": f"r += &format!(\"{{:?}}\", vec![{VAL[t]}, {VAL[t]}]);"}[k] for k, t in sorted(u["usages"]))
    s = f"pub fn {c}() -> String {{ let mut r = String::from(\"{c}{u['n']} \"); {corps} r }}\n" + ("let faux" if u.get("faux") == 1 else "fn faux() -> u32 { true }\n" if u.get("faux") == 2 else "fn faux<'a>() -> &'a String { let s = String::new(); &s }\n" if u.get("faux") == 3 else "")
    if c == "bas": s = f"pub fn g<T: std::fmt::Debug>(t: T) -> String {{ format!(\"<{texte}{{t:?}}>\") }}\n" + s
    s += f"#[inline(never)] pub fn gen_{c}<T: Default + std::fmt::Debug>() -> String {{ let mut r = String::from(\"{c}\"); {corps} r + &format!(\"{{:?}}\", T::default()) }}\n"  # instanciée plus loin : ses appels sont dans l'objet du programme
    if CRATES[c] and c in ("prog", "autre"): s += "fn main() { println!(\"{}\", " + c + "()); " + "".join(f"println!(\"{{}} {{}}\", {d}::{d}(), {d}::gen_{d}::<{'u64' if c == 'prog' else 'i64'}>()); " for d in CRATES[c]) + "}\n"
    return s
def attendu(c, e, texte):
    def corps(d): return "".join({"g": f"<{texte}{DIT[t]}>", "b": DIT[t], "v": f"[{DIT[t]}, {DIT[t]}]"}[k] for k, t in sorted(e[d]["usages"]))
    return "".join([f"{c}{e[c]['n']} {corps(c)}\n"] + [f"{d}{e[d]['n']} {corps(d)} {d}{corps(d)}0\n" for d in CRATES[c]])
def suite(g):
    r = random.Random(g); d = tempfile.mkdtemp(prefix="partagees-", dir=o.ou or R + "/target"); e = {c: {"n": 0, "usages": set()} for c in CRATES}; texte = 0; faits = morts = faux = 0
    for c, deps in CRATES.items():
        os.makedirs(f"{d}/{c}/src"); open(f"{d}/{c}/Cargo.toml", "w").write(f"[package]\nname = \"{c}\"\nversion = \"0.1.0\"\nedition = \"2024\"\n[dependencies]\n" + "".join(f"{x} = {{ path = \"../{x}\" }}\n" for x in deps))
    open(d + "/Cargo.toml", "w").write("[workspace]\nresolver = \"3\"\nmembers = [" + ", ".join(f'"{c}"' for c in CRATES) + "]\n")
    env = {k: v for k, v in os.environ.items() if not k.startswith(("CARGO", "RUST"))}; env.update(RUSTC=f"{T}/rustc", CARGO_BUILD_RUSTC_WRAPPER="", CARGO_NET_OFFLINE="true", CARGO_MAGASIN="0", CARGO_SEMIS="0", CARGO_TARGET_DIR=d + "/cible", CARGO_BUILD_JOBS="3", RUSTFLAGS="-Clinker-features=-lld -Awarnings", CARGO_TARGET_X86_64_UNKNOWN_LINUX_GNU_LINKER=os.path.expanduser("~/.cargo/cc-rapide"), CARGO_LOG="cargo::compiler::fingerprint::interface=debug,cargo::compiler::relink=debug", **({"CARGO_RACCORD_LOG": d + "/journal"} if o.raccord else {"CARGO_RACCORD": "0"}))
    ecrits = {}; histoire = []
    def ecris():
        for c in CRATES:
            s = source(c, e, texte)
            if ecrits.get(c) != s: open(f"{d}/{c}/src/{'main' if c in ('prog', 'autre') else 'lib'}.rs", "w").write(s); ecrits[c] = s
    def build(tue=None):
        p = subprocess.Popen([f"{T}/cargo", "build", "--workspace"], cwd=d, env=env, stdout=-1, stderr=subprocess.STDOUT, text=True, start_new_session=True)
        try: s = p.communicate(timeout=tue)[0]
        except subprocess.TimeoutExpired:
            os.killpg(p.pid, r.choice([2, 9])); s = p.communicate()[0]; return None, s
        return p.returncode, s
    try:
        for i in range(o.n):
            for _ in range(r.choice([1, 1, 1, 2, 3])):
                c = r.choice(list(CRATES)); x = r.random()
                if x < .75: e[c]["usages"] ^= {(r.choice("gbv"), r.choice(TYPES))}
                elif x < .9: e[c]["n"] += 1
                else: texte += 1
            y = r.random(); c = r.choice(list(CRATES))
            if y < .2: e[c]["faux"] = r.choice([1, 2, 3]); ecris(); k, s = build(); histoire.append(("faux", c, k)); assert k, s; del e[c]["faux"]; faux += 1
            elif y < .35: ecris(); k, s = build(r.uniform(.03, .3)); histoire.append(("tué", k)); morts += k is None
            if y < .35 and r.random() < .4: continue  # la correction vient avec la suite
            ecris(); k, s = build(); faits += 1; histoire.append((i, k)); open(d + "/dernier", "w").write(s)
            if k: return f"graine {g}, étape {i} : ÉCHEC\n{s[-3000:]}\n{histoire[-6:]}\n{d}", 1
            for c in ("prog", "autre"):
                x = subprocess.run([f"{d}/cible/debug/{c}"], capture_output=True, text=True).stdout; y = attendu(c, e, texte)
                if x != y: return f"graine {g}, étape {i} : FAUX {c}\n{x}\n--- attendu\n{y}\n{histoire[-6:]}\n{d}", 1
        if not o.garde: shutil.rmtree(d)
        return f"graine {g} : {faits} builds justes, {morts} tués, {faux} avec une erreur", 0
    except Exception as x: return f"graine {g} : {type(x).__name__} {x}\n{d}", 1
with cf.ThreadPoolExecutor(o.j) as ex:
    mal = 0
    for t, m in ex.map(suite, range(o.g, o.g + o.j)): print(t, flush=True); mal += m
sys.exit(bool(mal))
