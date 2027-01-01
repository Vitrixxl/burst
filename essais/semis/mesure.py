#!/usr/bin/env python3
"""mesure.py <chaîne> <projet> [build|check|test] [-n N] [-v variantes] [-j fils] : premier build d'un worktree neuf, puis première modification.
Variantes : base (tc/base, le rustc de l'utilisateur), froid (ni semis ni magasin), magasin (sans semis), semis (avec magasin si la chaîne en a un), sccache (CARGO_SEMIS=0, avec le rustc-wrapper de la machine), semis+sccache. Le dépôt mesuré est une copie, dans bench-semis/."""
import argparse, json, os, re, shutil, subprocess, sys, threading, time
R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); H = os.path.expanduser("~"); SRC = H + "/.cache/rustc-rapide/bench"
P = {"hub": dict(copie=["hub"], ws="hub", edit="crates/coeur/src/commandes.rs"), "natif": dict(copie=["natif", "scrambler", "data", "assets", "tests", "src"], ws="natif", edit="ui/src/timer.rs"), "fleet": dict(copie=["fleet", "api"], ws="fleet", edit="src/config.rs")}
a = argparse.ArgumentParser(); a.add_argument("chaine"); a.add_argument("projet"); a.add_argument("quoi", nargs="?", default="build"); a.add_argument("-n", type=int, default=1)
a.add_argument("-v", default="froid,semis"); a.add_argument("-j", default=""); a.add_argument("--garde", action="store_true"); a.add_argument("--refais", action="store_true"); o = a.parse_args()
T = f"{R}/tc/{o.chaine}/bin"; p = P[o.projet]; base = f"{R}/bench-semis/{o.projet}"; princ = base + "/principal"
vide = R + "/target/cargo-home-registre"
if not os.path.exists(vide): os.makedirs(vide); [os.symlink(f"{H}/.cargo/{x}", f"{vide}/{x}") for x in ("registry", "git") if os.path.exists(f"{H}/.cargo/{x}")]
ENV = {k: v for k, v in os.environ.items() if not k.startswith(("CARGO", "RUST", "GIT"))}
ENV.update(CARGO_HOME=vide, RUSTC=T + "/rustc", CARGO_NET_OFFLINE="true", CARGO_TERM_COLOR="never", CARGO_TARGET_X86_64_UNKNOWN_LINUX_GNU_LINKER=H + "/.cargo/cc-rapide")
if o.j: ENV["CARGO_BUILD_JOBS"] = o.j
CMD = {"build": ["build", "--workspace"], "check": ["check", "--workspace"], "test": ["test", "--no-run", "--workspace"]}[o.quoi]
if o.projet == "natif": CMD += ["--exclude", "guest"] if False else []
def sh(*c, cwd): r = subprocess.run(c, cwd=cwd, env=ENV, capture_output=True, text=True); assert r.returncode == 0, (c, r.stderr[-3000:]); return r.stdout
def anon(sid):
    t = 0
    for q in os.listdir("/proc"):
        if q.isdigit():
            try:
                if int(open(f"/proc/{q}/stat").read().rsplit(")", 1)[1].split()[3]) == sid: t += int(re.search(r"RssAnon:\s+(\d+)", open(f"/proc/{q}/status").read())[1]) // 1024
            except (OSError, TypeError, IndexError): pass
    return t
def lance(d, var, cmd=CMD, log="mesure"):
    env = dict(ENV)
    if not var.startswith("semis"): env["CARGO_SEMIS"] = "0"
    if var not in ("magasin", "semis"): env["CARGO_MAGASIN"] = "0"
    B = f"{R}/tc/base/bin" if var == "base" else T; env["RUSTC"] = B + "/rustc"
    env["CARGO_BUILD_RUSTC_WRAPPER"] = H + "/.cargo/rustc-cache" if var.endswith("sccache") else R + "/essai/semis/direct"
    if var.endswith("sccache"): env.update(SCCACHE_DIR=R + "/target/sccache", SCCACHE_SERVER_PORT="4998", SCCACHE_CACHE_SIZE="20G")  # le sien, pas celui de la machine
    l = f"{R}/logs/{log}-{o.projet}.log"; ecrit = lambda: int(re.search(r"\nwrite_bytes: (\d+)", open("/proc/self/io").read())[1])  # y compris les enfants terminés
    e = ecrit(); pic = 0
    with open(l, "wb") as f:
        t = time.monotonic(); q = subprocess.Popen([H + "/.cache/rustc-rapide/compte", B + "/cargo", *cmd], cwd=d, env=env, stdout=f, stderr=f, start_new_session=True)
        while q.poll() is None: pic = max(pic, anon(q.pid)); time.sleep(0.03)
        dt = time.monotonic() - t
    s = open(l).read(); assert q.returncode == 0, s[-3000:]
    gi, cpu = re.search(r"COMPTE ([\d.]+) Gi .* cpu ([\d.]+) s", s).groups()
    return dict(s=round(dt, 2), cpu=float(cpu), gi=float(gi), ram=pic, ecrits=round((ecrit() - e) / 1e6), crates=len(re.findall(r"^\s+(?:Compiling|Checking)", s, re.M)))
def edite(d, n):
    f = f"{d}/{p['edit']}"; s = open(f).read(); s = re.sub(r"\n    std::hint::black_box\(\d+u64\); // banc", "", s)
    m = re.search(r"\n(?:pub(?:\([a-z]+\))? )?(?:async )?fn [^\n;]*\{\n", s) or re.search(r"\nfn [^{;]*\{\n", s); open(f, "w").write(s[:m.end()-1] + f"\n    std::hint::black_box({n}u64); // banc" + s[m.end()-1:])
if not os.path.exists(princ):
    os.makedirs(princ)
    for x in p["copie"]: shutil.copytree(f"{SRC}/{x}", f"{princ}/{x}", ignore=shutil.ignore_patterns("target", ".git"), symlinks=True)
    open(princ + "/.gitignore", "w").write("target\n"); sh("git", "init", "-q", cwd=princ); sh("git", "add", "-A", cwd=princ); sh("git", "-c", "user.name=x", "-c", "user.email=x", "commit", "-qm", "x", cwd=princ)
marque = f"{princ}/{p['ws']}/target/chaine"
if o.refais or not os.path.exists(marque) or open(marque).read() != o.chaine: shutil.rmtree(f"{princ}/{p['ws']}/target", ignore_errors=True)
r = lance(f"{princ}/{p['ws']}", "semis", log="voisin"); open(marque, "w").write(o.chaine); print("voisin", json.dumps(r), flush=True)
if "sccache" in o.v:  # rempli d'avance, ailleurs
    d = base + "/remplit"; sh("git", "worktree", "add", "-q", "-f", d, "HEAD", cwd=princ) if not os.path.exists(d) else None; shutil.rmtree(f"{d}/{p['ws']}/target", ignore_errors=True); lance(f"{d}/{p['ws']}", "sccache"); shutil.rmtree(d); sh("git", "worktree", "prune", cwd=princ)
for var in o.v.split(","):
    for i in range(o.n):
        d = f"{base}/neuf-{var.replace('+', '-')}-{i}"; shutil.rmtree(d, ignore_errors=True); sh("git", "worktree", "prune", cwd=princ); sh("git", "worktree", "add", "-q", "--detach", d, cwd=princ); w = f"{d}/{p['ws']}"
        x = lance(w, var); edite(w, 1000 + i); y = lance(w, var); edite(w, 2000 + i); z = lance(w, var)
        for nom, r in (("premier build", x), ("première modification", y), ("deuxième modification", z)): print(f"{o.projet} {o.quoi} {var:14} {nom:22}", json.dumps(r), flush=True)
        if not o.garde: shutil.rmtree(d)
sh("git", "worktree", "prune", cwd=princ)
