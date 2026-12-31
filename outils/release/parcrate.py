#!/usr/bin/env python3
"""parcrate.py <chaîne> <dossier de suite.py> <étape E|C|R> : une modification, et le coût de chaque rustc et de chaque lien (note, edl)"""
import os, re, subprocess, sys
P = os.path.expanduser("~/.cache/rustc-partage"); tc, S, e = sys.argv[1:]; S = f"{P}/target/{S}"; D = S + "/src"; B = f"{P}/tc/{tc}/bin"; F = D + "/crates/coeur/src/commandes.rs"; N = "/tmp/note-pc"
env = {k: v for k, v in os.environ.items() if not k.startswith(("CARGO", "RUST")) or k == "CARGO_MODULE_CACHE"}; env.update(RUSTC=B + "/rustc", RUSTC_WRAPPER=P + "/outils/note", NOTE=N, CARGO_TARGET_X86_64_UNKNOWN_LINUX_GNU_LINKER=P + "/outils/edl", CC_VRAI=os.path.expanduser("~/.cargo/cc-rapide"), CARGO_TARGET_DIR=S + "/t", RUSTFLAGS="-Clinker-features=-lld --cap-lints=warn", CARGO_MAGASIN="0", CARGO_SEMIS="0", CARGO_BUILD_JOBS="6")
def go(): open(N, "w").close(); r = subprocess.run([P + "/outils/compte", "nice", "-n", "19", B + "/cargo", "build", "--release"], cwd=D, env=env, capture_output=True, text=True); assert not r.returncode, r.stderr[-900:]; return re.findall("COMPTE.*", r.stderr)[0]
s = open(F).read()
if "// banc" not in s: m = re.search(r"\n(?:pub(?:\([a-z]+\))? )?(?:async )?fn [^\n;]*\{\n", s); s = s[:m.end() - 1] + "\n    std::hint::black_box(5555555u64); // banc" + s[m.end() - 1:]; open(F, "w").write(s)
go(); m = re.search(r"\n    std::hint::black_box\((\d+)u64\); // banc", s)
s = s.replace(m[0], m[0].replace(m[1], str(int(m[1]) + 3)) + ("\n    std::hint::black_box(5u64); // banc" if e == "E" else ""), 1) if e != "R" else s + "\n"
if e == "V": s = "\n" + s
open(F, "w").write(s); print(e, go())
for l in open(N): x = l.rstrip("\n").split("\t"); print(f"   {x[0]:28} {x[1]:14} {float(x[4]) / 1000:7.2f} G  {float(x[5]):6.2f} s  cpu {float(x[6]):6.2f}  {x[7]} Mo")
