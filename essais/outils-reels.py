#!/usr/bin/env python3
"""outils-reels.py <chaîne> <référence> <projet> : clippy et rustdoc sur un vrai projet, à froid puis après une modification : mêmes messages, mêmes pages ?"""
import sys, os, json, subprocess, hashlib, shutil, re, time
R = os.path.expanduser("~/.cache/rustc-rapide"); c, ref, p = sys.argv[1:4]; P = json.load(open(R + "/projets.json"))[p]; d = f"{R}/bench/{P['dir']}"; f = f"{d}/{P['edit']}"
def cargo(t, quoi, T, plus=()):
    env = {**os.environ, "PATH": f"{R}/tc/{t}/bin:" + os.environ["PATH"], "CARGO_TARGET_DIR": T, "RUSTC": f"{R}/tc/{t}/bin/rustc", "RUSTDOC": f"{R}/tc/{t}/bin/rustdoc", "RUSTFLAGS": "-Clinker-features=-lld", "CARGO_MAGASIN": "0", "CARGO_SEMIS": "0", "CARGO_NET_OFFLINE": "true", "CARGO_BUILD_RUSTC_WRAPPER": "", "CARGO_TERM_COLOR": "never"}
    t0 = time.time(); q = subprocess.run([f"{R}/tc/{t}/bin/cargo", *quoi, "--message-format=json", *P["args"]], cwd=d, env=env, capture_output=True, text=True); dt = time.time() - t0
    m = []
    for l in q.stdout.splitlines():
        try: x = json.loads(l)
        except ValueError: continue
        if x.get("reason") == "compiler-message": m.append(x["message"]["rendered"])
    return q.returncode, sorted(m), dt, q.stderr
def pages(T):
    h = {}
    for r, s, F in os.walk(T + "/doc"):
        for x in F: h[os.path.relpath(r + "/" + x, T)] = hashlib.sha256(re.sub(rb"static\.files/[^\"' ]*|1\.100\.1[^<\"]*", b"", open(r + "/" + x, "rb").read())).hexdigest()
    return h
src = open(f).read()
for quoi in [x for x in (["clippy"], ["doc", "--no-deps"]) if len(sys.argv) < 5 or x[0] in sys.argv]:
    X = {}
    for t in (ref, c):
        T = f"{R}/target/outils-{t}"; shutil.rmtree(T, ignore_errors=True); open(f, "w").write(src)
        a = cargo(t, quoi, T); open(f, "w").write("// une ligne\n" + src + "\npub fn essai_de_clippy(x: Vec<u8>) -> bool { let y = x.len(); return y == 0 }\n"); b = cargo(t, quoi, T); open(f, "w").write(src)
        X[t] = (a[0], a[1], b[0], b[1], pages(T) if quoi[0] == "doc" else {}); print(f"{quoi[0]:7} {t:10} code {a[0]} {b[0]}  {len(a[1])} puis {len(b[1])} messages  {a[2]:.1f} s puis {b[2]:.1f} s", "" if a[0] == 0 else a[3][-400:], flush=True)
        if "--garde" not in sys.argv: shutil.rmtree(T, ignore_errors=True)
    A, B = X[ref], X[c]; dp = [x for x in set(A[4]) | set(B[4]) if A[4].get(x) != B[4].get(x)]
    print(f"{quoi[0]} : messages {'identiques' if A[1] == B[1] and A[3] == B[3] else 'DIFFÉRENTS'} ; {len(B[4])} pages, {len(dp)} différentes {sorted(dp)[:6]}")
    if A[1] != B[1] or A[3] != B[3]:
        import difflib; print("\n".join(list(difflib.unified_diff("\n".join(A[1] + A[3]).splitlines(), "\n".join(B[1] + B[3]).splitlines(), lineterm="", n=1))[:30]))
