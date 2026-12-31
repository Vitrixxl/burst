#!/usr/bin/env python3
"""jetons.py <chaîne> [tours] : Cargo sous un make. Une petite crate fausse devant de grosses crates, arrêtées en plein travail : à la fin, tous les
jetons du make sont rendus, plus aucun rustc ne tourne, et la main est rendue bien avant la fin de ce travail. Avec et sans --keep-going."""
import fcntl, os, shutil, subprocess, sys, tempfile, time
R = os.path.expanduser("~/.cache/rustc-rapide"); t = sys.argv[1]; n = int(sys.argv[2]) if len(sys.argv) > 2 else 5; D = tempfile.mkdtemp(prefix="jetons-"); JETONS = 8
def ecrit(p, x): os.makedirs(os.path.dirname(f"{D}/{p}"), exist_ok=True); open(f"{D}/{p}", "w").write(x)
gros = "\n".join(f"pub fn f{i}(x: &[u32]) -> Vec<String> {{ let mut o = Vec::new(); for (i, v) in x.iter().enumerate() {{ if *v > {i} {{ o.push(format!(\"{{v}} {{i}} {{}}\", v + {i})); }} }} o.sort(); o.iter().map(|s| s.trim().to_string()).collect() }}" for i in range(6000))
ecrit("Cargo.toml", '[workspace]\nresolver = "3"\nmembers = ["bas", "haut1", "haut2", "seule"]\n')
for c, dep, src in (("bas", "", "pub fn a() -> usize { p() }\nfn p() -> usize { let v = vec![1]; let w = v; v.len() + w.len() }\n" + "\n".join(gros.splitlines()[:300])), ("haut1", 'bas = { path = "../bas" }\n', "pub fn b() -> usize { bas::a() }\n" + gros), ("haut2", 'bas = { path = "../bas" }\n', "pub fn b() -> usize { bas::a() }\n" + gros), ("seule", "", gros)):
    ecrit(c + "/Cargo.toml", f'[package]\nname = "{c}"\nversion = "0.1.0"\nedition = "2024"\n[dependencies]\n{dep}'); ecrit(c + "/src/lib.rs", src)
rate = 0
for tour in range(n):
    for o in ([], ["--keep-going"]):
        r, w = os.pipe(); os.write(w, b"+" * (JETONS - 1)); os.set_inheritable(r, True); os.set_inheritable(w, True); shutil.rmtree(D + "/t", ignore_errors=True)
        e = {k: v for k, v in os.environ.items() if not k.startswith(("CARGO", "RUST"))}; e.update(MAKEFLAGS=f"-j{JETONS} --jobserver-auth={r},{w}", RUSTC=f"{R}/tc/{t}/bin/rustc", CARGO_BUILD_RUSTC_WRAPPER="", CARGO_MAGASIN="0", CARGO_SEMIS="0", CARGO_TERM_COLOR="never")
        s = time.time(); q = subprocess.run([f"{R}/tc/{t}/bin/cargo", "check", "--offline", "--target-dir", D + "/t", "-p", "haut1", "-p", "haut2", *(["-p", "seule"] if tour % 2 else []), *o], cwd=D, env=e, pass_fds=(r, w), capture_output=True, text=True); s = time.time() - s
        fcntl.fcntl(r, fcntl.F_SETFL, os.O_NONBLOCK); rendus = 0
        try: rendus = len(os.read(r, 1000))
        except BlockingIOError: pass
        restent = subprocess.run(["pgrep", "-fc", D], capture_output=True, text=True).stdout.strip(); err = [l for l in q.stderr.splitlines() if l.startswith("error")]
        ok = rendus == JETONS - 1 and restent == "0" and q.returncode == 101 and len(err) == 2; rate += not ok
        print(f"{'ok  ' if ok else 'RATÉ'} {' '.join(o) or '(simple)':12} {'avec une crate à part' if tour % 2 else '':22} {s:5.2f} s, jetons rendus {rendus}/{JETONS - 1}, rustc restants {restent}, erreurs {len(err)}"); os.close(r); os.close(w)
print(f"{t} : {2 * n} builds, {rate} ratés"); shutil.rmtree(D); sys.exit(bool(rate))
