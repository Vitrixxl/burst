#!/usr/bin/env python3
"""asm_va_et_vient.py <chaîne> <copie du projet> <fichier> <début de fonction> --ou dossier [-n tours] [--raccord] : ajoute puis retire de l'assembleur (qui fait passer les crates à LLVM) dans une fonction
générique d'une bibliothèque, et regarde si un objet garde l'ancienne version."""
import argparse, glob, os, re, subprocess, sys
a = argparse.ArgumentParser(); a.add_argument("chaine"); a.add_argument("projet"); a.add_argument("fichier"); a.add_argument("fonction"); a.add_argument("--ou", required=True); a.add_argument("-n", type=int, default=20); a.add_argument("--raccord", action="store_true"); a.add_argument("--cpus", default="0-11"); o = a.parse_args()
R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); T = f"{R}/tc/{o.chaine}/bin"; D = o.ou + "/cible"; os.makedirs(o.ou, exist_ok=True)
env = {k: v for k, v in os.environ.items() if not k.startswith(("CARGO", "RUST"))}; env.update(RUSTC=f"{T}/rustc", CARGO_BUILD_RUSTC_WRAPPER="", CARGO_NET_OFFLINE="true", CARGO_TERM_COLOR="never", CARGO_MAGASIN="0", CARGO_SEMIS="0", CARGO_BUILD_JOBS="5", RUSTFLAGS="-Clinker-features=-lld -Awarnings", CARGO_TARGET_DIR=D,
  CARGO_TARGET_X86_64_UNKNOWN_LINUX_GNU_LINKER=os.path.expanduser("~/.cargo/cc-rapide"), CARGO_LOG="cargo::compiler::fingerprint::interface=debug,cargo::compiler::relink=debug,cargo::compiler::job_queue=info", CARGO_RACCORD_LOG=o.ou + "/journal", **({"RUSTC_RACCORD_CHECK": "1"} if o.raccord else {"CARGO_RACCORD": "0"}))
f = f"{o.projet}/{o.fichier}"; s = open(f).read(); i = s.index(o.fonction); i = s.index("{\n", i) + 2; mal = 0
def build(t, nom):
    open(f, "w").write(t); p = subprocess.run(["nice", "-n", "19", "taskset", "-c", o.cpus, f"{T}/cargo", "build"], cwd=o.projet, env=env, capture_output=True, text=True); open(f"{o.ou}/{nom}", "w").write(p.stderr); return p.returncode, p.stderr
def anciens(marque):
    r = []
    for x in glob.glob(D + "/debug/build/*/*/fingerprint/link-*/*.o") + glob.glob(D + "/debug/lib*.rlib"):
        if marque in open(x, "rb").read(): r.append(os.path.basename(x))
    return r
try:
    c, e = build(s, "froid"); assert c == 0, e[-2000:]
    for n in range(o.n):
        m = f"marque_{n:04}_"; x = f'if std::hint::black_box(false) {{ unsafe {{ std::arch::asm!("nop", "/* {n} */") }}; eprintln!("{m}"); }}\n'; c, e = build(s[:i] + x + s[i:], "avec"); assert c == 0, e[-3000:]; k = len(anciens(m.encode())); subprocess.run(f'rm -rf {o.ou}/uses-avec; mkdir {o.ou}/uses-avec; for x in {D}/debug/build/*/*/fingerprint/uses-bin*; do cp $x {o.ou}/uses-avec/; done', shell=True)
        c, e = build(s, "sans"); r = anciens(m.encode())
        if c or r: print(f"tour {n} : code {c}, {k} objets avec la marque, puis restent {r}\n" + e[-1500:], flush=True); mal = 1; subprocess.run(["cp", "-a", "--reflink=auto", o.ou, o.ou + "-ecart"]); break
        if n % 5 == 0: print(f"tour {n} : {k} objets avec la marque, puis aucun", flush=True)
finally: open(f, "w").write(s)
sys.exit(mal)
