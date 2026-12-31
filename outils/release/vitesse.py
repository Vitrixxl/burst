#!/usr/bin/env python3
"""vitesse.py <dossier> <a> <b> : les programmes <dossier>/{a,b}/<version> (rg ou just) font le même travail ; instructions de b par rapport à a, travail par travail (moyenne géométrique sur les versions, pire et meilleur)"""
import math, os, re, subprocess, sys
D, a, b = os.path.abspath(sys.argv[1]), *sys.argv[2:]; C = os.path.expanduser("~/.cache/rustc-rapide"); R = next(d for d in (C + "/src/patch-uni/", os.path.expanduser("~/.cache/rustc-partage/src/arbre/")) if os.path.isdir(d)); O = next(d for d in (C + "/partage/compte", os.path.expanduser("~/.cache/rustc-partage/outils/compte")) if os.path.exists(d)); S = [R + x for x in ("compiler", "library")]; J = "/tmp/vitesse-justfile"
open(J, "w").write("set shell := ['bash', '-c']\nexport A := 'x' + \"y\\n\" + `echo 1`\n" + "".join(f"v{i} := if A == 'x{i}' {{ 'a' }} else {{ uppercase('b{i}') + join('a', 'b{i}') + replace_regex('foo{i}', 'o+', 'z') }}\n\n# doc {i}\n[group('g{i % 7}')]\n[private]\nr{i} a b='c{i}' *c: {'r%d' % (i - 1) if i else ''}\n    @echo {{{{a}}}} {{{{v{i}}}}} \"{{{{b + 'x'}}}}\"\n    if true; then echo {i}; fi\n\n# doc p {i}\np{i} x='1': (r{i} 'a' v{i})\n    echo {{{{ x }}}}\n\n" for i in range(600)))
RG = {"tout": ["-n", ".", *S], "json": ["--json", "let|fn", *S], "remplace": ["-r", "X$1", r"(\w+)::", *S], "contexte": ["-C2", "-n", "unsafe", *S], "couleurs": ["--color=always", "-n", "--column", "fn", *S], "regex": ["-n", r"\w+_\w+\(.*self\)", *S], "multi": ["-U", r"fn \w+\([^)]*\)\s*->\s*Option", *S], "fichiers": ["--files", *S], "compte": ["-c", "-i", "error|warning|fatal", *S], "seuls": ["-o", "-w", r"\w{12,}", *S], "stats": ["--stats", "-q", "struct", *S], "vimgrep": ["--vimgrep", "e", S[0] + "/rustc_middle"], "types": ["--type-list"], "aide": ["--help"]}
JU = {"dump": ["--dump"], "dump json": ["--dump", "--dump-format", "json"], "liste": ["--list"], "evalue": ["--evaluate"], "resume": ["--summary"], "groupes": ["--groups"], "montre": ["--show", "p7"], "variables": ["--variables"], "essai à blanc": ["--dry-run", "p300"]}
def go(p, args):
    j = p.split("/")[-3].startswith(("just", "tir-just")); r = subprocess.run([O, "nice", "-n", "39", *(["taskset", "-c", "0-7"] if "patch-uni" in R else []), p, *(["--justfile", J] if j else ["-j1", "--sort", "path"] if args[0] not in ("--type-list", "--help") else []), *args], capture_output=True, cwd="/tmp"); return float(re.search(rb"COMPTE ([\d.]+)", r.stderr)[1]), r.stdout, r.returncode
V = [v for v in os.listdir(f"{D}/{a}") if os.path.exists(f"{D}/{b}/{v}")]; W = JU if os.path.basename(D.rstrip("/")).startswith(("just", "tir-just")) else RG; T = []
for w, args in W.items():
    l = []
    for v in V:
        x, y = go(f"{D}/{a}/{v}", args), go(f"{D}/{b}/{v}", args); assert x[1:] == y[1:] or w in ("json", "stats"), (w, v)
        if x[0] > .002: l.append(y[0] / x[0])
        else: print("   trop court", w, x[0]); break
    if l: g = math.exp(sum(map(math.log, l)) / len(l)); T.append(g); print(f"{w:14} {100 * g - 100:+6.2f} %   de {100 * min(l) - 100:+6.2f} à {100 * max(l) - 100:+6.2f}   ({len(l)} versions, {x[0]:.3f} G)", flush=True)
print(f"en tout {100 * math.exp(sum(map(math.log, T)) / len(T)) - 100:+.2f} %")
