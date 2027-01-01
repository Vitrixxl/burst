#!/usr/bin/env python3
"""nombre.py <chaîne> : combien de fils rustc prend pour chaque compilation d'une petite crate, lancée par Cargo.
Une bibliothèque, son programme du même nom et leurs essais ne doivent pas se prendre l'un pour l'autre : à froid, chacun a tous ses fils ; refaits, un seul.
Le nombre vient de /proc : les fils du frontal s'appellent « rustc », et vivent du début à la fin."""
import collections, os, re, shutil, subprocess, sys, tempfile
R = os.path.expanduser("~/.cache/rustc-rapide"); c = sys.argv[1]; B = f"{R}/tc/{c}/bin"; d = tempfile.mkdtemp(prefix="nombre-")
def ecrit(f, t): os.makedirs(os.path.dirname(f"{d}/{f}"), exist_ok=True); open(f"{d}/{f}", "w").write(t)
ecrit("note.sh", '''#!/bin/bash
# un fichier par rustc : ce qu'il compile, puis le plus grand nombre de fils « rustc » vus
case " $* " in *" --crate-name p "*) ;; *) exec "$@";; esac
g=lib; case " $* " in *" --crate-type bin "*) g=bin;; esac; case " $* " in *" --test "*) case " $* " in *" src/main.rs "*) g=bin;; *) g=lib;; esac; g=$g+essais;; esac
"$@" & p=$!; m=0; while [ -d /proc/$p/task ]; do n=$(cat /proc/$p/task/*/comm 2>/dev/null | grep -cx rustc); [ $n -gt $m ] && m=$n; sleep 0.01; done; wait $p; r=$?; echo "$g $m" > $NOTE/$p; exit $r
'''); os.chmod(f"{d}/note.sh", 0o755)
ecrit("p/Cargo.toml", '[package]\nname = "p"\nversion = "0.1.0"\nedition = "2024"\n')
F = "\n".join(f"pub fn f{i}(x: &[u32]) -> Vec<String> {{ x.iter().filter(|v| **v > {i}).map(|v| format!(\"{{v}}-{i}\")).collect() }}" for i in range(400))
T = "\n#[cfg(test)] mod essais { #[test] fn un() { assert_eq!(super::f1(&[5]).len(), 1) } }\n"
ecrit("p/src/lib.rs", F + T); ecrit("p/src/main.rs", F + "\nfn main() { println!(\"{}\", p::f1(&[5]).len() + f2(&[5]).len()) }" + T)
demi = len(os.sched_getaffinity(0)) // 2; FROID, CHECK = min(6, demi), min(12, demi)  # cette crate a beaucoup de fonctions : jusqu'à douze fils pour un check (burst 11), quatre avant
def fils(n): return 1 if n < 4 else (n - 3) // 4 + 1 + ((n - 3) % 4 > 1)  # la réserve en compte 1 + 4 (n - 1), plus les deux premiers
def cargo(*a, ou="p", cible="t", **e):
    shutil.rmtree(d + "/note", True); os.makedirs(d + "/note")
    env = {k: v for k, v in os.environ.items() if not k.startswith(("CARGO_", "RUST"))}
    env.update(RUSTC=B + "/rustc", RUSTC_WRAPPER=d + "/note.sh", NOTE=d + "/note", CARGO_TARGET_DIR=d + "/" + cible, CARGO_MAGASIN="0", CARGO_SEMIS="0", CARGO_NET_OFFLINE="true"); env.update(e)
    if not cible: del env["CARGO_TARGET_DIR"]
    r = subprocess.run([B + "/cargo", *a], cwd=d + "/" + ou, env=env, capture_output=True, text=True)
    if r.returncode: sys.exit(r.stderr[-1500:])
    V = collections.defaultdict(list); [V[g].append(int(n)) for g, n in (open(f"{d}/note/{f}").read().split() for f in os.listdir(d + "/note"))]; return {g: [fils(n) for n in sorted(v)] for g, v in V.items()}
rates = 0
def veut(nom, vu, **attendu):
    global rates
    attendu = {k.replace("_", "+"): [v] for k, v in attendu.items()}; bon = vu == attendu; rates += not bon; print(("ok    " if bon else "RATÉ  ") + f"{nom} : {vu}" + ("" if bon else f", attendu {attendu}"))
def touche(): [open(f"{d}/p/src/{f}.rs", "a").write("\n") for f in ("lib", "main")]
try:
    veut("check à froid", cargo("check"), lib=CHECK, bin=CHECK)
    veut("premier build après un check", cargo("build"), lib=FROID, bin=FROID)
    veut("premiers essais après un build", cargo("test", "--no-run"), lib_essais=FROID, bin_essais=FROID)
    touche(); veut("build après une modification", cargo("build"), lib=1, bin=1)
    touche(); veut("essais après une modification", cargo("test", "--no-run"), lib=1, lib_essais=1, bin_essais=1)  # le programme normal ne sert qu'aux fichiers de tests/
    shutil.rmtree(d + "/t"); veut("essais à froid", cargo("test", "--no-run"), lib=FROID, lib_essais=FROID, bin_essais=FROID)
    shutil.rmtree(d + "/t"); veut("nombre imposé", cargo("build", RUSTC_JOBS_FRONTEND="3"), lib=3, bin=3)
    for s in [os.path.join(x, s) for x, D, _ in os.walk(d + "/t/debug/incremental") for s in D if s.startswith("s-")]: os.rename(s, re.sub(r"-[^-]*$", "-working", s))
    touche(); veut("après un build interrompu", cargo("build"), lib=FROID, bin=FROID)
    # un autre worktree du même dépôt : une crate modifiée part du graphe de son voisin, et n'a qu'un fil
    g = lambda *a: subprocess.run(["git", "-c", "user.name=x", "-c", "user.email=x", *a], cwd=d + "/p", check=True, capture_output=True); ecrit("p/.gitignore", "target\n"); g("init", "-q"); g("add", "."); g("commit", "-qm", "x")
    cargo("build", cible="", CARGO_SEMIS="1"); g("worktree", "add", "-q", d + "/v"); [open(f"{d}/v/src/{f}.rs", "a").write("\n") for f in ("lib", "main")]
    veut("premier build d'un autre worktree, modifié", cargo("build", ou="v", cible="", CARGO_SEMIS="1"), lib=1, bin=1)
finally: shutil.rmtree(d, True)
print(f"{c} : {rates} raté(s) sur 9"); sys.exit(rates > 0)
