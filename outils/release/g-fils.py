#!/usr/bin/env python3
"""g-fils.py <chaîne> <projet> <jobs> : combien de fils tournent vraiment à la fois dans tous les rustc d'un build --release, après une modification du fond de l'espace de travail et à froid (crates de l'espace de travail seules),
avec et sans le graphe. Regardé toutes les 4 ms dans /proc : fils en train de calculer (état R), et fils présents."""
import glob, os, re, shutil, statistics as st, subprocess, sys, time
P = os.environ["PARTAGE"]; tc, projet, jobs = sys.argv[1:4]; B = f"{P}/tc/{tc}/bin"; S = f"{P}/target/fils-{projet}-{tc}"; shutil.rmtree(S, ignore_errors=True); os.makedirs(S); shutil.copytree(f"{P}/bench/{projet}", S + "/src", symlinks=True); projet == "fleet" and os.symlink(f"{P}/bench/api", S + "/api")
base = {k: v for k, v in os.environ.items() if not k.startswith(("CARGO", "RUST"))}
def go(g):
    env = {**base, "RUSTC": B + "/rustc", "CARGO_BUILD_RUSTC_WRAPPER": "", "CARGO_TARGET_DIR": f"{S}/t{g}", "RUSTFLAGS": "-Clinker-features=-lld --cap-lints=warn", "CARGO_MAGASIN": "0", "CARGO_SEMIS": "0", "CARGO_BUILD_JOBS": jobs, "CARGO_RELEASE_GRAPH": g}
    if g == "1": env["RUSTC_RELEASE_GRAPH"] = "1"
    p = subprocess.Popen(["nice", "-n", "19", B + "/cargo", "build", "--release", "-q"], cwd=S + "/src", env=env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, process_group=0); actifs, presents = [], []; d = time.time(); pids = {}; vu = 0
    while p.poll() is None:
        if time.time() - vu > .05:
            vu = time.time(); pids = {}
            for q in os.listdir("/proc"):
                if q.isdigit():
                    try:
                        s = open(f"/proc/{q}/stat").read(); f = s[s.rindex(")") + 2:].split()
                        if int(f[2]) == p.pid and "(rustc)" in s: pids[q] = 1
                    except (OSError, ValueError): pass
        a = n = 0
        for q in pids:
            try:
                for t in os.listdir(f"/proc/{q}/task"): s = open(f"/proc/{q}/task/{t}/stat").read(); n += 1; a += s[s.rindex(")") + 2] == "R"
            except OSError: pass
        actifs.append(a); presents.append(n); time.sleep(.004)
    if p.returncode: sys.exit(p.stderr.read().decode()[-2000:])
    if not any(presents): sys.exit("aucun rustc vu : cet essai ne mesure rien")
    actifs.sort(); return f"{time.time() - d:5.1f} s ; actifs : pointe {actifs[-1]}, 99 % du temps sous {actifs[int(len(actifs) * .99)]}, moyenne {st.mean(actifs):.1f} ; présents : pointe {max(presents)}"
paquets = {m[1] for f in glob.glob(S + "/src/**/Cargo.toml", recursive=True) if (m := re.search(r'^\[package\][^\[]*?^name\s*=\s*"([^"]+)"', open(f).read(), re.S | re.M))}
for g in "01": go(g)
for quoi in ("à froid", "modifié", "encore"):
    for g in "01":
        if quoi == "à froid": [shutil.rmtree(f"{S}/t{g}/release/build/{n}", ignore_errors=True) for n in paquets]
        else: [os.utime(f) for f in glob.glob(S + "/src/**/*.rs", recursive=True)]
        print(f"{projet}, {jobs} tâches, {quoi:8}, {'avec' if g == '1' else 'sans'} le graphe : {go(g)}", flush=True)
shutil.rmtree(S)
