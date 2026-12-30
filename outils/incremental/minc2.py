#!/usr/bin/env python3
"""minc.py <chaîne> [build|check] [-n 2] [-j fils] [-f drapeaux] [modifs...] : coût de rustc sur fleet après chaque modification.
Modifs : const (une constante), ligne (une ligne de plus dans le corps), appel (un appel générique de plus), rien (espace en fin de fichier), froid."""
import argparse, json, os, re, shutil, subprocess, sys, random
R = os.path.dirname(os.path.abspath(__file__))
a = argparse.ArgumentParser(); a.add_argument("tc"); a.add_argument("mode", nargs="?", default="build"); a.add_argument("-n", type=int, default=2)
a.add_argument("-j"); a.add_argument("-f", default=""); a.add_argument("-c", default="1.100.1"); a.add_argument("-t"); a.add_argument("modifs", nargs="*", default=[])
o = a.parse_args(); mods = o.modifs or ["const", "ligne", "appel", "rien"]
D = f"{R}/bench/fleet-{o.t or o.tc}"; F = D + "/src/routes/projects.rs"  # à chaque chaîne sa copie : elles peuvent tourner ensemble
if not os.path.isdir(D): shutil.copytree(R + ("/target/src-meta/fleet" if os.path.isdir(R + "/target/src-meta/fleet") else "/bench/fleet"), D)
T = f"{R}/target/{o.t or 'm-' + o.tc}"; J = f"/tmp/minc-{os.getpid()}.jsonl"
env = {**os.environ, "RUSTC_WRAPPER": R + "/enrobe.py", "CARGO_NET_OFFLINE": "true", "CARGO_TARGET_DIR": T, "RUSTC": f"{R}/tc/{o.tc}/bin/rustc",
       "RUSTFLAGS": ("-Clinker-features=-lld " + o.f).strip(), "RUSTC_BOOTSTRAP": "1", "MESURE": J}
if o.j: env["RUSTC_JOBS_FRONTEND"] = o.j
base = re.sub(r"\n    std::hint::black_box\([^\n]*// banc", "", open(F).read()).rstrip("\n") + "\n"
m = re.search(r"\n(?:pub(?:\([a-z]+\))? )?(?:async )?fn [^\n;]*\{\n", base); p = m.end() - 1
met = lambda x: base[:p] + "".join("\n    std::hint::black_box(" + y + "); // banc" for y in x) + base[p:]
def ecrit(s): open(F, "w").write(s)
def go():
    open(J, "w").close(); r = subprocess.run([f"{R}/tc/{o.c}/bin/cargo", o.mode, "--lib"], cwd=D, env=env, stderr=subprocess.PIPE, text=True)
    if r.returncode: ecrit(base); open("/tmp/minc-erreur.txt", "w").write(r.stderr); sys.exit("ÉCHEC, voir /tmp/minc-erreur.txt\n" + "\n".join(l[:300] for l in r.stderr.splitlines() if re.match(r"error|thread|note: |internal", l))[:2500])
    l = open(J).read().splitlines(); return json.loads(l[-1]) if l else None
k = random.randrange(10**8, 9 * 10**8); lignes = ["%du64" % k]
def modif(q):
    global k, lignes
    k += 1
    if q == "const": lignes[0] = "%du64" % k; ecrit(met(lignes))
    elif q == "ligne": lignes.append("%du64" % k); ecrit(met(lignes))
    elif q == "appel": lignes.append("vec![[%du32; %d]].iter().map(|x| x.len()).sum::<usize>()" % (k, k % 9973 + 7)); ecrit(met(lignes))
    elif q == "rien": ecrit(met(lignes) + "\n" * (k % 50 + 1))
def dit(q, r): print(f"{o.tc:10} {o.mode:5} {q:6} mur {r['mur']:6.2f} s  cpu {r.get('task-clock', 0):6.2f} s  instr {r.get('instructions', 0):7.2f} G  cycles {r.get('cycles', 0):7.2f} G  anon {r['anon']:5d} Mo  rss {r['rss']:5d} Mo  défauts {r.get('page-faults', 0)}", flush=True)
ecrit(met(lignes)); r = go()
if r: dit("amorce", r)
if "froid" in mods:
    for d in os.listdir(T + "/debug/incremental") if os.path.isdir(T + "/debug/incremental") else []:
        if d.startswith("grosse_crate"): shutil.rmtree(T + "/debug/incremental/" + d)
    modif("const"); dit("froid", go()); mods = [x for x in mods if x != "froid"]
modif("const"); go()
for q in mods:
    rs = []
    for _ in range(o.n): modif(q); rs.append(go())
    rs = [r for r in rs if r]
    if not rs: continue
    dit(q, min(rs, key=lambda r: r["mur"]))
ecrit(base)
