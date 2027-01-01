#!/usr/bin/env python3
"""projets.py <chaîne> [-n projets] [-j N] [-g graine] : des bibliothèques dont la documentation est tirée au hasard, modifiées cinq fois de suite, et `cargo test` comparé à l'officiel à chaque étape.
Même sortie standard, mêmes erreurs (durées mises à part), même code. Compte les fois où rustdoc ne s'est pas lancé : sans cela l'essai ne prouverait rien. Le cargo officiel passe parfois dans le même dossier entre deux."""
import argparse, collections, concurrent.futures as cf, os, random, re, shutil, subprocess, sys, tempfile
R = os.path.expanduser("~/.cache/rustc-rapide"); a = argparse.ArgumentParser(); a.add_argument("tc"); a.add_argument("-n", type=int, default=40); a.add_argument("-j", type=int, default=4); a.add_argument("-g", type=int, default=1); a.add_argument("--ref", default="1.100.1"); a.add_argument("--garde", action="store_true"); o = a.parse_args(); S = tempfile.mkdtemp(prefix="ex-", dir="/dev/shm")
for t in (o.tc, o.ref):  # un rustdoc qui compte ses lancements
    os.makedirs(f"{S}/bin-{t}"); open(f"{S}/bin-{t}/rustdoc", "w").write(f'#!/bin/sh\ncase " $* " in *" --test "*) echo x >> "$EX_COMPTE";; esac\nexec {R}/tc/{t}/bin/rustdoc "$@"\n'); os.chmod(f"{S}/bin-{t}/rustdoc", 0o755)
RIEN = ["Un texte.", "Une liste :\n\n- un\n- deux\n    suite\n", "```text\nx = 1\n```", "```json\n{}\n```", "~~~sh\nls\n~~~", "  - a\n    - b\n\n      suite de b", "| a    | b |\n|------|---|\n| 1    | 2 |", "`code` en ligne", "> ```toml\n> a = 1\n> ```", "1. un\n\n   ```console\n   $ ls\n   ```", "<pre>\n    a\n</pre>"]
IGN = ["```ignore\nlet x = ;\n```", "Avant.\n\n```ignore\nfoo()\n```\n\nAprès.\n\n```ignore\nbar()\n```", "- a\n\n  ```ignore\n  f();\n  ```"]
OUI = ["```\nassert!(true);\n```", "```rust\nlet _ = 1;\n```", "```no_run\nloop {}\n```", "Texte :\n\n    assert_eq!(1, 1);\n", "-     let a = 1;", "```should_panic\npanic!();\n```", "```compile_fail\nlet x: u8 = \"\";\n```", "~~~\n~~~", "```ignore-windows\nlet _ = 2;\n```", "```text,ignore\nx\n```", "```edition2018\nlet _ = 3;\n```", "\tassert!(true);"]
LOUCHE = ["```rust2021\nlet _ = 1;\n```", "```compile-fail\nx\n```", "```Should-Panic\nx\n```", "```ignore text\nx\n```", "```{.rust}\nlet _ = 1;\n```", "```E0308\nlet x: u8 = 1i8;\n```"]
class P:
    def __init__(s, g): s.r = random.Random(g); s.ton = s.r.choice([0, 0, 0, 1, 1, 2]); s.ed = s.r.choice(["2018", "2021", "2024", "2024"]); s.n = s.r.randint(2, 7); s.el = [s.element(i) for i in range(s.n)]; s.attrs = s.r.choice(["", "", "", "#![warn(missing_docs)]", "#![deny(unused)]", "#![doc(test(attr(allow(unused))))]", "#![allow(dead_code)]"]); s.macro = s.r.random() < .3
    def doc(s):
        x = s.r.random(); L = RIEN if s.ton == 0 or x < .5 else IGN if s.ton == 1 or x < .75 else OUI if x < .95 else LOUCHE; return "\n\n".join(s.r.choice(L) for _ in range(s.r.choice([1, 1, 2])))
    def element(s, i): return [s.r.choice(["fn", "fn", "struct", "enum", "trait", "impl", "mod", "const", "use", "macro", "corps", "externe", "type", "cfgdoc", "cfgattr", "inutile", "inclus", "parmacro", "cible", "union"][: 20 if s.r.random() < .4 else 13]), f"n{i}_{s.r.randrange(99)}", s.doc(), s.doc(), s.r.choice(["///", "///", "///", "/**", "#[doc", "// "])]
    def com(s, d, st, ind=""):
        if st == "/**": return ind + "/** " + d.replace("*/", "") + "\n" + ind + "*/\n" if "```" not in d or True else ""
        if st == "#[doc": return "".join(f'{ind}#[doc = {chr(34)}{l.replace(chr(92), chr(92) * 2).replace(chr(34), chr(92) + chr(34))}{chr(34)}]\n' for l in d.split("\n"))
        return "".join(f"{ind}{st} {l}\n" for l in d.split("\n"))
    def texte(s):
        T = [s.attrs, s.com(s.doc0, "//!")]
        if s.macro: T.append("macro_rules! fab { ($(#[$m:meta])* $n:ident) => { $(#[$m])* pub fn $n() {} } }")
        for k, n, d, e, st in s.el:
            c, c2 = s.com(d, st), s.com(e, "///", "    ")
            T.append({"fn": f"{c}pub fn {n}() {{}}", "struct": f"{c}pub struct S{n} {{\n{c2}    pub a: u8,\n}}", "enum": f"{c}pub enum E{n} {{\n{c2}    A,\n    B(u8),\n}}", "trait": f"{c}pub trait T{n} {{\n{c2}    fn f();\n}}", "impl": f"/// t\npub struct I{n};\n{c}impl I{n} {{\n{c2}    pub fn m() {{}}\n}}", "mod": f"{c}pub mod m{n} {{\n{s.com(e, '//!', '    ')}\n    /// x\n    pub fn g() {{}}\n}}",
                "const": f"{c}pub const C{n}: u8 = 1;".replace("Cn", "CN"), "use": f"{c}pub use std::cmp::Ordering as O{n};", "macro": f"{c}#[macro_export] macro_rules! mac_{n} {{ () => {{}} }}", "corps": f"/// t\npub fn {n}() {{\n{c2}    fn dedans() {{}}\n    dedans()\n}}", "externe": f"unsafe extern \"C\" {{\n{c2}    pub fn ex_{n}();\n}}", "type": f"{c}pub type Y{n} = u8;", "union": f"{c}pub union U{n} {{\n{c2}    pub a: u8,\n}}",
                "cfgdoc": f"#[cfg({s.r.choice(['doc', 'doctest', 'any(doc, unix)', 'not(doctest)', 'all(windows, doc)'])})]\n{c}pub fn {n}() {{}}", "cfgattr": f"#[cfg_attr(doctest, doc = \"```\\n\\nlet _ = 1;\\n```\")]\npub fn {n}() {{}}", "inutile": f"mod u{n} {{ use std::mem; }}", "inclus": f"#[doc = include_str!(\"../{s.r.choice(['LISEZ.md', 'RIEN.md'])}\")]\npub fn {n}() {{}}", "parmacro": f"fab! {{ {c}{n} }}" if s.macro else f"{c}pub fn {n}() {{}}", "cible": f"#[target_feature(enable = \"avx512f\")]\n{c}pub fn {n}() {{}}"}[k])
        return "\n\n".join(T) + "\n\n#[test] fn essai() {}\n"
    doc0 = "La crate."
    def change(s):
        r = s.r; c = r.random(); e = r.choice(s.el)
        if c < .25: e[2] = s.doc()
        elif c < .4: e[3] = s.doc()
        elif c < .5: s.ton = r.choice([0, 1, 2]); e[2] = s.doc()
        elif c < .6: e[1] += "x"
        elif c < .7: s.doc0 = s.doc()
        elif c < .8: s.el.insert(r.randrange(len(s.el)), s.element(len(s.el) + 50))
        elif c < .9 and len(s.el) > 1: s.el.pop(r.randrange(len(s.el)))
def trie(t):  # les essais tournent ensemble : leur ordre n'est pas fixe
    L = t.split("\n"); i = 0
    while i < len(L):
        j = i
        while j < len(L) and L[j].startswith("test ") and not L[j].startswith("test result"): j += 1
        L[i:j] = sorted(L[i:j]); i = max(j, i + 1)
    return "\n".join("".join(sorted(l)) if re.fullmatch(r"[.iF]+", l) else l for l in L)
def net(t, d): return trie(re.sub(r"/tmp/rustdoctest\w+", "/tmp/X", re.sub(r"thread '([^']*)' \(\d+\)", r"thread '\1'", net0(t, d))))
def net0(t, d): return re.sub(r"(finished in|ran in|compilation took|target\(s\) in) [0-9.]+m?s", r"\1 N", re.sub(r"-[0-9a-f]{16}|/[0-9a-f]{16}/", "-H", t.replace(d, "D")))
def lance(t, d, args, env={}):
    c = f"{d}/compte"; open(c, "w").close(); q = subprocess.run([f"{R}/tc/{t}/bin/cargo", "test", "--offline", *args], cwd=f"{d}/p", capture_output=True, text=True, errors="replace", timeout=300, env={k: v for k, v in os.environ.items() if not k.startswith(("CARGO", "RUST"))} | {"RUSTC": f"{R}/tc/{t}/bin/rustc", "PATH": f"{S}/bin-{t}:/usr/bin:/bin", "EX_COMPTE": c, "CARGO_TARGET_DIR": f"{d}/t", "CARGO_HOME": f"{d}/h", "RUSTC_WRAPPER": "", "CARGO_TERM_COLOR": "never", "CARGO_MAGASIN": "0", "CARGO_SEMIS": "0"} | env)
    return q.returncode, net(q.stdout, d), net(q.stderr, d), open(c).read().count("x")
def un(g):
    p = P(g); r = random.Random(g * 7); C = collections.Counter(); D = {t: f"{S}/{g}-{t}" for t in (o.tc, o.ref)}; E = []
    for d in D.values(): os.makedirs(f"{d}/p/src"); open(f"{d}/p/Cargo.toml", "w").write(f'[package]\nname = "ess"\nversion = "0.1.0"\nedition = "{p.ed}"\n'); open(f"{d}/p/RIEN.md", "w").write("# Titre\n\n```sh\nls\n```\n"); open(f"{d}/p/LISEZ.md", "w").write("# Titre\n\n```\nassert!(true);\n```\n")
    for k in range(6):
        t = p.texte() if k != 3 else t  # une fois rien ne change
        args = r.choice([[], [], [], ["--doc"], ["--", "--nocapture"], ["n1"], ["--", "--skip", "n2"], ["-q"], ["--", "--list"], ["--no-fail-fast"], ["--release"]]); env = r.choice([{}] * 8 + [{"RUST_TEST_THREADS": "2"}, {"RUST_TEST_SHUFFLE": "1"}])
        if k == 4 and g % 3 == 0:  # l'officiel recompile dans le même dossier, avec notre rustc : ce qui était noté ne vaut plus rien
            p.change(); t = p.texte(); d = D[o.tc]; open(f"{d}/p/src/lib.rs", "w").write(t); subprocess.run([f"{R}/tc/{o.ref}/bin/cargo", "build", "--offline"], cwd=f"{d}/p", capture_output=True, env=os.environ | {"RUSTC": f"{R}/tc/{o.tc}/bin/rustc", "CARGO_TARGET_DIR": f"{d}/t", "RUSTC_WRAPPER": ""})
        for d in D.values():
            if not os.path.exists(f"{d}/p/src/lib.rs") or open(f"{d}/p/src/lib.rs").read() != t: open(f"{d}/p/src/lib.rs", "w").write(t)
        x, y = lance(o.tc, D[o.tc], args, env), lance(o.ref, D[o.ref], args, env); C["étapes"] += 1
        m = lambda e: "\n".join(re.sub(r" \(\d+ duplicates?\)", "", l) for l in e.splitlines() if not re.match(r"\s*(Compiling|Finished|Running|Blocking)|warning: `ess`", l))
        if "shuffle" in str(env).lower(): x, y = [(a, re.sub(r"seed: \d+", "seed: N", "\n".join(sorted(b.splitlines()))), c, n) for a, b, c, n in (x, y)]
        if y[0] == y[0] == 101 and "could not compile `ess`" in y[2] and "could not compile `ess`" in x[2]: C["ne compile pas"] += 1; p.change(); continue
        if (x[0], x[1], m(x[2])) != (y[0], y[1], m(y[2])): E.append(f"étape {k} {args} {env} : codes {x[0]} {y[0]}\n--- nous\n{x[1][-900:]}{m(x[2])[-700:]}\n--- officiel\n{y[1][-900:]}{m(y[2])[-700:]}"); break
        if y[3]: C["rustdoc évité" if not x[3] else "rustdoc lancé"] += 1; C["évité à tort impossible"] += 0
        if x[3] and y[3] and re.search(r"ok\. 0 passed; 0 failed; \d+ ignored[^\n]*\s*$", y[1]): C["lancé pour rien"] += 1
        if not x[3] and y[3]: C["  sans exemple" if "running 0 tests\n\ntest result: ok. 0 passed; 0 failed; 0 ignored" in y[1].split("running")[-1] or "running 0 tests" in y[1].rsplit("\nrunning", 1)[-1] or True and y[1].rstrip().endswith("finished in N") and " 0 ignored" in y[1].rsplit("test result", 1)[-1] else "  tous ignorés"] += 1
        p.change()
    for d in D.values():
        if not E and not o.garde: shutil.rmtree(d)
    return g, E, C
T = collections.Counter(); n = 0
with cf.ThreadPoolExecutor(o.j) as x:
    for g, e, c in x.map(un, range(o.g, o.g + o.n)):
        T += c
        if e: n += 1; print(f"projet {g} ({S}/{g}-…) : {e[0]}", flush=True)
print(f"{o.tc} : {o.n} projets, {n} en écart ; " + ", ".join(f"{k.strip()} {v}" for k, v in T.items()))
if not n and not o.garde: shutil.rmtree(S)
sys.exit(bool(n))
