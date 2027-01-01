"""plusieurs.py <copies> <places> <passages> <chaîne[@VAR=valeur]…> : plusieurs copies de la grosse crate vérifiées en même temps dans un même espace de travail, sans build précédent.
Fils qui tournent vraiment et RAM propre de tous les rustc, toutes les 20 ms : les jetons de Cargo doivent borner le tout."""
import json, os, re, resource, shutil, subprocess, sys, time
R = os.path.expanduser("~/.cache/rustc-rapide"); K, N, P, *C = sys.argv[1:]; K, N, P = int(K), int(N), int(P); S = f"{R}/target/plusieurs"; src = f"{R}/bench/fleet"; nom = re.search(r'(?m)^name = "([^"]+)"', open(src + "/Cargo.toml").read())[1]
shutil.rmtree(S, True); os.makedirs(S)
for v in ("api",): os.path.exists(f"{R}/bench/{v}") and os.symlink(f"{R}/bench/{v}", f"{S}/{v}")
for i in range(K):
    shutil.copytree(src, f"{S}/f{i}", ignore=shutil.ignore_patterns("target", "rustc-ice*", ".git", "tests")); t = open(f"{S}/f{i}/Cargo.toml").read().replace(f'name = "{nom}"', f'name = "{nom}-{i}"', 1); t = re.sub(r"(?ms)^\[profile.*?(?=^\[|\Z)", "", t); open(f"{S}/f{i}/Cargo.toml", "w").write(t)
shutil.copy(src + "/Cargo.lock", S); open(S + "/Cargo.toml", "w").write('[workspace]\nresolver = "3"\nmembers = [' + ", ".join(f'"f{i}"' for i in range(K)) + "]\n")
def photo(sid):
    ram = actifs = n = 0
    for q in os.listdir("/proc"):
        if not q.isdigit(): continue
        try:
            if int(open(f"/proc/{q}/stat").read().rsplit(")", 1)[1].split()[3]) != sid: continue
            if b"--crate-name" not in open(f"/proc/{q}/cmdline", "rb").read(): continue
            n += 1; ram += int(re.search(r"RssAnon:\s+(\d+)", open(f"/proc/{q}/status").read())[1]) // 1024
            for t in os.listdir(f"/proc/{q}/task"): actifs += open(f"/proc/{q}/task/{t}/stat").read().rsplit(")", 1)[1].split()[0] == "R"
        except (OSError, TypeError, IndexError): pass
    return n, ram, actifs
for p in range(P):
    for c in C:
        tc, _, e = c.partition("@"); T = f"{S}/t-{tc}"; env = {k: v for k, v in os.environ.items() if not k.startswith(("CARGO", "RUST"))}; env.update(RUSTC=f"{R}/tc/{tc}/bin/rustc", RUSTC_WRAPPER="", CARGO_BUILD_RUSTC_WRAPPER="", CARGO_TARGET_DIR=T, CARGO_MAGASIN="0", CARGO_SEMIS="0", CARGO_NET_OFFLINE="true", RUSTFLAGS="-Clinker-features=-lld --cap-lints=allow")
        cmd = [f"{R}/tc/{tc}/bin/cargo", "check", "--workspace", "--lib", f"-j{N}"]
        if not os.path.exists(T):
            q = subprocess.run(cmd, cwd=S, env=env, capture_output=True, text=True)
            if q.returncode: sys.exit(q.stderr[-1500:])
        shutil.rmtree(T + "/debug/incremental", True); [os.utime(f"{S}/f{i}/src/lib.rs") for i in range(K)]; time.sleep(1)
        if e: env.update([e.split("=", 1)])
        u = resource.getrusage(resource.RUSAGE_CHILDREN); a = time.time(); q = subprocess.Popen(["systemd-run", "--user", "--scope", "-q", "nice", "-n", "19", *cmd], cwd=S, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True); X = []; U = []; cg = None; ici = open("/proc/self/cgroup").read()
        while q.poll() is None:  # le CPU consommé, d'après le noyau : exact, lui
            try:
                if cg is None and (g := open(f"/proc/{q.pid}/cgroup").read()) != ici and ".scope" in g: cg = "/sys/fs/cgroup" + g.strip().split("::", 1)[1] + "/cpu.stat"
                if cg: U.append((time.time(), int(open(cg).read().split()[1]) / 1e6))
            except OSError: pass
            if len(U) % 5 == 0: X.append(photo(q.pid))
            time.sleep(.01)
        F = []; k = 0
        for t, v in U:
            if t - U[k][0] >= .05: F.append((v - U[k][1]) / (t - U[k][0])); k = U.index((t, v))
        F.sort()
        d = time.time() - a; v = resource.getrusage(resource.RUSAGE_CHILDREN); cpu = v.ru_utime + v.ru_stime - u.ru_utime - u.ru_stime; A = sorted(x[2] for x in X if x[0]); loin = sum(x > N for x in A) / max(1, len(A))
        print(f"{c:34} {K} crates, -j{N} : {d:5.1f} s, CPU {cpu:5.1f} s, {cpu / d:4.1f} cœurs en moyenne ; fils actifs : milieu {A[len(A) // 2]}, 99 % sous {A[int(len(A) * .99)]}, au plus {A[-1]}, au-dessus de {N} pendant {100 * loin:.1f} % du temps ; RAM propre au plus {max(x[1] for x in X)} Mo ; cœurs consommés par fenêtre de 50 ms : milieu {F[len(F) // 2]:.1f}, 99 % sous {F[int(len(F) * .99)]:.1f}, au plus {F[-1]:.1f} ; code {q.returncode}", flush=True)
shutil.rmtree(S, True)
