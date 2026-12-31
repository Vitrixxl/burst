#!/usr/bin/env python3
"""chaos.py <chaîne> <projet> <tours> [--check] [--graine n] [--reference] : builds à froid pendant lesquels des rustc tirés au hasard sont gelés un moment (SIGSTOP puis SIGCONT).
Toute attente mal faite entre deux crates finit par se voir : erreur, blocage (120 s sans fin) ou octets différents d'un build tranquille sans interface précoce."""
import hashlib, os, random, re, signal, subprocess, sys, threading, time
F = os.path.dirname(os.path.abspath(__file__)); R = os.path.dirname(os.path.dirname(F)); a = sys.argv[1:]; g = lambda n, d: int(a[a.index(n) + 1]) if n in a else d; graine = g("--graine", 1); c, p, tours = [x for i, x in enumerate(a) if not x.startswith("--") and (i == 0 or a[i - 1] != "--graine")]
sys.argv = [R + "/precoce/compare.py", p, c] + (["--check"] if "--check" in a else []); s = open(R + "/precoce/compare.py").read().split("(A, ma, ta), (B, mb, tb)")[0]; exec(s.replace("__file__", repr(R + "/precoce/compare.py")).replace("target/compare-{p}", "target/chaos-{p}").replace("subprocess.run([cg", "gele([cg"))
import random as hasard; actif = False
def gele(cmd, cwd, env, capture_output, text):
    env = {**env, "CARGO_LOG": "cargo::compiler::job_queue::stages=debug"}
    q = subprocess.Popen(cmd, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True); fini = threading.Event(); n = [0]; bloque = [False]
    def singe():
        t0 = time.time()
        while not fini.wait(hasard.uniform(.005, .03)):
            if time.time() - t0 > 400: bloque[0] = True; os.killpg(q.pid, signal.SIGKILL); return
            if not actif: continue
            L = []
            for x in os.listdir("/proc"):
                try:
                    if x.isdigit() and int(open(f"/proc/{x}/stat").read().rsplit(")", 1)[1].split()[3]) == q.pid and open(f"/proc/{x}/comm").read().startswith("rustc"): L.append(int(x))
                except (OSError, IndexError): pass
            for x in hasard.sample(L, min(len(L), hasard.choice((1, 1, 2, 4)))):
                try: os.kill(x, signal.SIGSTOP); n[0] += 1
                except OSError: continue
                threading.Timer(hasard.choice((.02, .1, .1, .4, 1.5)), lambda x=x: relache(x)).start()
    def relache(x):
        try: os.kill(x, signal.SIGCONT)
        except OSError: pass
    t = threading.Thread(target=singe); t.start(); o, e = q.communicate(); fini.set(); t.join()
    if bloque[0]: print("BLOQUÉ\n" + e[-1500:]); sys.exit(3)
    print(f"  {n[0]} gels, {len(re.findall('starts ahead of', e))} départs en avance", end="", flush=True); e = "\n".join(l for l in e.splitlines() if "job_queue::stages" not in l); return subprocess.CompletedProcess(cmd, q.returncode, o, e)
A, ma, ta = un(c + ":sans"); print(f"  référence {ta:.0f} s"); actif = True; mauvais = 0
BRUIT = re.compile(P.get("bruit", "^$"))  # projets.json, propre à chaque machine : ce qui change déjà d'un build à l'autre sans rien faire
for t in range(int(tours)):
    hasard.seed(graine + t); B, mb, tb = un(c); D = [f for f in sorted(set(A) | set(B)) if A.get(f) != B.get(f) and not BRUIT.search(f)]; M = set(ma) ^ set(mb); M = [m for m in M if not re.match(r"\s*(Compiling|Checking) ", m)]
    print(f"  tour {t + 1} (graine {graine + t}) : {tb:.0f} s, {len(D)} fichiers différents sur {len(A)}, {len(M)} messages différents", flush=True); mauvais += bool(D or M); print("\n".join("    " + x for x in (D + M)[:8]), end="\n" if D or M else "")
print(f"{p} : {tours} tours, {mauvais} mauvais"); shutil.rmtree(T, ignore_errors=True); sys.exit(mauvais > 0)
