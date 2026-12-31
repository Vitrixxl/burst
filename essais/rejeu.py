#!/usr/bin/env python3
"""rejeu.py <chaîne> <projet> [-n commits] [-j fils] [--saut N] : du vrai code qui change. Rejoue les derniers commits d'un projet public (cloné dans rejeu/<projet>),
du plus ancien au plus récent, dans un même dossier de construction incrémental : build, check et essais à chaque commit, avec -Zincremental-verify-ich, qui réencode tout et
s'arrête si un morceau repris est périmé. Tous les quelques commits, un build à froid à côté : mêmes messages, et les essais du projet donnent le même résultat des deux côtés."""
import argparse, os, re, shutil, subprocess, sys, time
R = os.path.expanduser("~/.cache/rustc-rapide"); a = argparse.ArgumentParser(); a.add_argument("tc"); a.add_argument("projet"); a.add_argument("-n", type=int, default=16); a.add_argument("-j", type=int, default=3); a.add_argument("--froid", type=int, default=5); a.add_argument("--saut", type=int, default=0); o = a.parse_args()
S = f"{R}/rejeu/{o.projet}"; W = f"{R}/rejeu/w-{o.projet}-{o.tc}"; subprocess.run(["git", "-C", S, "worktree", "remove", "--force", W], capture_output=True); shutil.rmtree(W, ignore_errors=True); subprocess.run(["git", "-C", S, "worktree", "prune"])
C = subprocess.run(["git", "-C", S, "log", "--first-parent", "--format=%h", f"--skip={o.saut}", "-n", str(o.n), "--", "*.rs"], capture_output=True, text=True).stdout.split()[::-1]
subprocess.run(["git", "-C", S, "worktree", "add", "-q", "--detach", W, C[0]], check=True); shutil.rmtree(f"{W}-t", ignore_errors=True)
T = f"{R}/tc/{o.tc}/bin"; env = {k: v for k, v in os.environ.items() if not k.startswith(("CARGO", "RUST"))}
env.update(CARGO_HOME=f"{R}/rejeu/cargo-home", RUSTC=T + "/rustc", RUSTDOC="/bin/true", CARGO_MAGASIN="0", CARGO_SEMIS="0", CARGO_TERM_COLOR="never", CARGO_BUILD_JOBS=str(o.j), LC_ALL="C", RUST_TEST_THREADS=str(o.j), RUSTC_JOBS_FRONTEND="2", RUSTC_BOOTSTRAP="1", CARGO_PROFILE_DEV_INCREMENTAL="true", CARGO_PROFILE_TEST_INCREMENTAL="true")
env.update({k: v for k, v in os.environ.items() if k.startswith(("RUSTC_CHECK_SHORTCUTS", "RUSTC_IMAGE"))})
IMAGE = "RUSTC_IMAGE" in os.environ  # -Zincremental-info coupe l'image
if IMAGE: env["RUSTC_IMAGE_LOG"] = f"{R}/logs/{o.tc}/image-{o.projet}.txt"
F = "-Clinker-features=-lld -Zincremental-verify-ich" + ("" if IMAGE else " -Zincremental-info")
def go(args, cible, **e): return subprocess.run(["nice", "-n", "39", T + "/cargo", *args], cwd=W, env={**env, "CARGO_TARGET_DIR": f"{W}-t/{cible}", "RUSTFLAGS": F, **e}, capture_output=True, text=True, errors="replace")
def messages(e): return sorted(set(l for l in e.splitlines() if l.startswith(("error", "warning")) and "generated" not in l))
def essais(t): return sorted(re.sub(r"finished in.*", "", l) for l in t.splitlines() if re.match(r"test .* \.\.\. (FAILED|ignored)|test result", l))
repris = ecrits = rates = compares = 0; t0 = time.time()
for i, c in enumerate(C):
    subprocess.run(["git", "checkout", "-q", "-f", c], cwd=W, check=True); subprocess.run([T + "/cargo", "fetch", "-q"], cwd=W, env=env, capture_output=True)
    for args in (["build", "--workspace"], ["check", "--workspace", "--all-targets"], ["test", "--workspace", "--no-run"]):
        q = go(args, "inc")
        for m in re.finditer(r"metadata: (\d+) parts? (?:are |were )?kept.*?(\d+) (?:are |were )?encoded", q.stderr): repris += int(m[1]); ecrits += int(m[2])
        if "panicked" in q.stderr or "internal compiler error" in q.stderr or "SIG" in q.stderr: rates += 1; print(f"  {c} {args[0]} : PLANTÉ\n" + q.stderr[max(q.stderr.find("panicked") - 200, 0):][:900], flush=True)
        open(f"{W}-t/{args[0]}.err", "w").write(q.stderr)
    if i and (i % o.froid == 0 or i == len(C) - 1):
        compares += 1; shutil.rmtree(f"{W}-t/froid", ignore_errors=True); d = []
        for args in (["build", "--workspace"], ["check", "--workspace", "--all-targets"]):
            x, y = go(args, "inc"), go(args, "froid")
            if (x.returncode, messages(x.stderr)) != (y.returncode, messages(y.stderr)): d.append(f"{args[0]} : codes {x.returncode} {y.returncode}, messages {sorted(set(messages(x.stderr)) ^ set(messages(y.stderr)))[:3]}")
        x, y = go(["test", "--workspace", "--lib", "--bins", "--tests", "--no-fail-fast"], "inc"), go(["test", "--workspace", "--lib", "--bins", "--tests", "--no-fail-fast"], "froid"); ex, ey = essais(x.stdout), essais(y.stdout)
        if ex != ey: d.append(f"essais : {[z for z in ex if z not in ey][:3]} contre {[z for z in ey if z not in ex][:3]}")
        rates += bool(d); print(f"  {c} ({i + 1}/{len(C)}, {time.time() - t0:.0f} s) : {'; '.join(d) or 'comme à froid'}, {sum(int(m) for l in ex for m in re.findall(r'(\d+) passed', l))} essais", flush=True)
if IMAGE: J = open(env["RUSTC_IMAGE_LOG"]).read() if os.path.exists(env["RUSTC_IMAGE_LOG"]) else ""; print(f"  image : prise {J.count('Written')} fois, rouverte {J.count('image opened')} fois, dont {J.count('updated after')} menées au bout")
print(f"{o.tc} {o.projet} : {len(C)} commits, {3 * len(C)} builds contrôlés, {compares} comparés à froid, morceaux repris {repris}, réécrits {ecrits}, {rates} ratés, {time.time() - t0:.0f} s")
subprocess.run(["git", "-C", S, "worktree", "remove", "--force", W]); shutil.rmtree(f"{W}-t", ignore_errors=True) if not rates else None; sys.exit(bool(rates))
