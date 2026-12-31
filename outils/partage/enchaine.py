#!/usr/bin/env python3
"""enchaine.py <chaîne> <projet> <étapes…> : commandes cargo à la suite dans un même dossier target, chacune comptée, et chaque rustc à part.
Étapes : check build test clippy release (…+at : --all-targets, …+lib : --lib), E (une ligne de plus), C (une constante), S (dossier effacé).
Sortie : logs/ench-<chaîne>-<projet>-<nom>.tsv (NOM=…) et un résumé. Les options --env X=Y s'ajoutent à l'environnement."""
import os, re, subprocess, sys, shutil, random, time, resource
P = os.path.expanduser("~/.cache/rustc-partage"); a = [x for x in sys.argv[1:] if not x.startswith("--env=")]; plus = dict(x[6:].split("=", 1) for x in sys.argv[1:] if x.startswith("--env="))
tc, projet, *etapes = a; nom = os.environ.get("NOM", "x"); J = os.environ.get("J", "4")
MOD = {"hub": "crates/coeur/src/commandes.rs", "fleet": "src/routes/projects.rs", "essai": "src/lib.rs"}[projet]
D = f"{P}/bench/{projet}-{tc}-{nom}"
if not os.path.isdir(D): shutil.copytree(f"{P}/bench/{projet}", D, symlinks=True)
T = f"{P}/target/{projet}-{tc}-{nom}"; F = f"{D}/{MOD}"; L = f"{P}/logs/ench-{tc}-{projet}-{nom}.tsv"; note = f"/tmp/note-{os.getpid()}"
B = f"{P}/tc/{tc}/bin"; env = {k: v for k, v in os.environ.items() if not k.startswith("CARGO")}
env.update(RUSTC=B + "/rustc", RUSTC_WRAPPER=P + "/outils/note", NOTE=note, CARGO_NET_OFFLINE="true", CARGO_TARGET_DIR=T, RUSTFLAGS="-Clinker-features=-lld", CARGO_MAGASIN="0", CARGO_SEMIS="0", CARGO_TARGET_X86_64_UNKNOWN_LINUX_GNU_LINKER=P + "/outils/edl", CC_VRAI=os.path.expanduser("~/.cargo/cc-rapide"), PATH=B + ":" + os.environ["PATH"], **plus)
orig = re.sub(r"\n#\[allow\(dead_code\)\]\nfn neuve_\d+[^}]*\} // banc-fin", "", re.sub(r"\n    std::hint::black_box\([^\n]*// banc", "", open(F).read())); m = re.search(r"\n(?:pub(?:\([a-z]+\))? )?(?:async )?fn [^\n;]*\{\n", orig); p = m.end() - 1
k = random.randrange(10**8, 9 * 10**8); lignes = ["%du64" % k]
def ecrit(): open(F, "w").write(orig[:p] + "".join("\n    std::hint::black_box(" + y + "); // banc" for y in lignes) + orig[p:])
def cmd(e):
    s, *o = e.split("+"); r = {"release": ["build", "--release"], "testr": ["test", "--release", "--no-run"], "clippyr": ["clippy", "--release"], "test": ["test", "--no-run"]}.get(s, [s])
    return [B + "/cargo", *r, "-q", "--offline", "-j", J, *[{"at": "--all-targets", "lib": "--lib", "tests": "--tests"}[x] for x in o]]
log = open(L, "a"); ecrit(); n = 0; print(f"{tc} {projet} {nom}   {time.strftime('%T')}  charge {os.getloadavg()[0]:.1f}")
try:
    for e in etapes:
        if e == "S": shutil.rmtree(T, ignore_errors=True); print("-- dossier effacé"); continue
        if e == "R": orig += "\n"; ecrit(); print("-- une ligne vide à la fin"); continue
        if e == "F": k += 1; orig = orig.rstrip("\n") + f"\n#[allow(dead_code)]\nfn neuve_{k}(x: u32) -> u32 {{\n    x + 1\n}} // banc-fin\n"; ecrit(); print("-- une fonction de plus"); continue
        if e in "EC":
            k += 1; time.sleep(0.05)
            if e == "E": lignes.append("%du64" % k)
            else: lignes[0] = "%du64" % k
            ecrit(); print("-- une ligne de plus" if e == "E" else "-- une constante"); continue
        open(note, "w").close(); n += 1; o0 = resource.getrusage(resource.RUSAGE_CHILDREN).ru_oublock; r = subprocess.run([P + "/outils/compte", *cmd(e)], cwd=D, env=env, capture_output=True, text=True); m = re.search(r"COMPTE ([\d.]+) Gi\s+mur ([\d.]+) s\s+cpu ([\d.]+)", r.stderr)
        l = [x.rstrip("\n").split("\t") for x in open(note)]
        if r.returncode: print("ÉCHEC", e, r.stderr[-1500:]); break
        liens = [x for x in l if x[1] == "lien"]; l = [x for x in l if x[1] != "lien"]; som = sum(float(x[4]) for x in l) / 1000; sl = sum(float(x[4]) for x in liens) / 1000
        print(f"{e:12} {float(m[1]):8.2f} G  mur {float(m[2]):7.2f} s  cpu {float(m[3]):7.2f} s  écrit {(resource.getrusage(resource.RUSAGE_CHILDREN).ru_oublock - o0) / 2048:6.0f} Mo  {len(l):3} rustc, {som:8.2f} G dont {len(liens):3} liens {sl:7.2f} G {sum(float(x[5]) for x in liens):6.2f} s  " + ("  ".join(f"{x[0]}:{x[1]} {float(x[4])/1000:.1f}G/{float(x[5]):.2f}s" for x in l) if len(l) < 9 else ""), flush=True)
        for x in l + liens: log.write("\t".join([str(n), e, *x]) + "\n")
        log.write("\t".join([str(n), e, "TOTAL", m[1], m[2], m[3]]) + "\n"); log.flush()
finally: open(F, "w").write(re.sub(r"\n#\[allow\(dead_code\)\]\nfn neuve_\d+[^}]*\} // banc-fin", "", orig).rstrip("\n") + "\n"); os.path.exists(note) and os.unlink(note)
