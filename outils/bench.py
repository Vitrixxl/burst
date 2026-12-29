#!/usr/bin/env python3
"""Banc de compilation : bench.py <config> [-p projets] [-s scénarios] [-n répétitions]
Une config est un dict d'environnement dans configs.json. Tout passe hors sccache (on mesure le compilateur)."""
import argparse, json, os, re, resource, shutil, subprocess, sys, threading, time
R = os.path.dirname(os.path.abspath(__file__))
B = R + "/bench"
PROJ = json.load(open(R + "/projets.json"))  # {"nom": {"dir": dossier sous bench/, "edit": fichier à modifier, "args": []}} : propre à chaque machine
def edit(path, n):
    s = open(path).read()
    s = re.sub(r"\n    std::hint::black_box\(\d+u64\); // banc", "", s)
    if n is not None:
        # le premier corps de fonction qui n'est ni const ni dans un trait
        m = re.search(r"\n(?:pub(?:\([a-z]+\))? )?(?:async )?fn [^\n;]*\{\n", s) or re.search(r"\nfn [^{;]*\{\n", s)
        s = s[:m.end()-1] + f"\n    std::hint::black_box({n}u64); // banc" + s[m.end()-1:]
    open(path, "w").write(s)
NCPU = os.cpu_count()
def etat():
    c = list(map(int, open("/proc/stat").readline().split()[1:9])); occupe = (sum(c) - c[3] - c[4]) / os.sysconf("SC_CLK_TCK")
    io = int(re.search(r"full.*total=(\d+)", open("/proc/pressure/io").read()).group(1)) / 1e6
    return occupe, io
def calme(attente=600):
    """Attend que les autres laissent la machine tranquille : moins de 8 % de CPU et presque pas d'attente disque pendant 3 s."""
    fin = time.monotonic() + attente
    while True:
        a, i = etat(); time.sleep(3); b, j = etat()
        if (b - a) / (3 * NCPU) < 0.13 and (j - i) / 3 < 0.05: return True
        if time.monotonic() > fin: return False
def run(cmd, cwd, env, log):
    a, i = etat(); r = run_(cmd, cwd, env, log); b, j = etat()
    autres = max(0, (b - a) - r[1]) / (r[0] * NCPU); io = (j - i) / r[0]
    return (*r, round(100 * autres), round(100 * io), *PIC)
def anon(sid):
    """RAM propre (hors fichiers partagés) de tous les processus de la session sid, en Mo, et la plus grosse."""
    t = m = 0
    for p in os.listdir("/proc"):
        if not p.isdigit(): continue
        try:
            if int(open(f"/proc/{p}/stat").read().rsplit(")", 1)[1].split()[3]) != sid: continue
            r = int(re.search(r"RssAnon:\s+(\d+)", open(f"/proc/{p}/status").read()).group(1)) // 1024
            t += r; m = max(m, r)
        except (OSError, AttributeError, IndexError): pass
    return t, m
PIC = [0, 0]
def run_(cmd, cwd, env, log):
    r0 = resource.getrusage(resource.RUSAGE_CHILDREN); t = time.monotonic(); PIC[:] = [0, 0]
    with open(log, "ab") as f:
        c = subprocess.Popen([R + "/compte", *cmd], cwd=cwd, env=env, stdout=f, stderr=f, start_new_session=True)
        fin = threading.Event()
        def sonde():
            while not fin.wait(0.1):
                x, y = anon(c.pid); PIC[0] = max(PIC[0], x); PIC[1] = max(PIC[1], y)
        th = threading.Thread(target=sonde); th.start(); code = c.wait(); dt = time.monotonic() - t; fin.set(); th.join()
    r1 = resource.getrusage(resource.RUSAGE_CHILDREN)
    cpu = r1.ru_utime - r0.ru_utime + r1.ru_stime - r0.ru_stime
    if code: sys.exit(f"ÉCHEC {cmd} dans {cwd} : {log}")
    m = re.findall(rb"COMPTE ([\d.]+)", open(log, "rb").read()); PIC.append(float(m[-1]) if m else 0)
    return round(dt, 2), round(cpu, 1)
def main():
    a = argparse.ArgumentParser(); a.add_argument("config"); a.add_argument("-p", default=",".join(PROJ))
    a.add_argument("-s", default="dev,dev-inc,check,check-inc"); a.add_argument("-n", type=int, default=3)
    a.add_argument("--cold", type=int, default=1); a.add_argument("--keep", action="store_true"); a.add_argument("--vite", action="store_true", help="sans attendre le calme")
    o = a.parse_args()
    cfg = json.load(open(R + "/configs.json"))[o.config]
    env = dict(os.environ); env.update(CARGO_BUILD_RUSTC_WRAPPER="", CARGO_NET_OFFLINE="true", CARGO_TERM_COLOR="never")
    env.update({k: v.replace("$R", R) for k, v in cfg.get("env", {}).items()})
    cargo = cfg.get("cargo", "cargo").replace("$R", R); extra = [x.replace("$R", R) for x in cfg.get("args", [])]
    out = os.environ.get("RESULTATS", R + "/resultats.jsonl"); os.makedirs(R + "/logs", exist_ok=True)
    for p in o.p.split(","):
        P = PROJ[p]; d = f"{B}/{P['dir']}"; f = f"{d}/{P['edit']}"
        for s in o.s.split(","):
            kind, inc = s.split("-")[0], s.endswith("-inc")
            tgt = f"{R}/target/{o.config}/{p}"; env["CARGO_TARGET_DIR"] = tgt
            sub = {"dev": ["build"], "wt": ["build"], "check": ["check"], "release": ["build", "--release"], "test": ["test", "--no-run"]}[kind]
            cmd = [cargo, *sub, *P["args"], *extra]; log = f"{R}/logs/{o.config}-{p}-{s}.log"; open(log, "w").close()
            res = []
            if not o.vite: calme()
            if inc:
                edit(f, 0); run(cmd, d, env, log)
                for i in range(1, o.n + 1):
                    edit(f, i + int(time.time()) % 100000 * 10); res.append(run(cmd, d, env, log))
                edit(f, None)
            elif kind == "wt":  # un nouveau worktree : cible vide, dépendances déjà dans sccache
                edit(f, None); sc = f"{R}/sccache/{o.config}"; os.makedirs(sc, exist_ok=True)
                e = {**env, "CARGO_BUILD_RUSTC_WRAPPER": os.path.expanduser("~/.local/bin/sccache"), "SCCACHE_DIR": sc, "SCCACHE_CACHE_SIZE": "20G", "SCCACHE_SERVER_UDS": f"{sc}.sock", "SCCACHE_IGNORE_SERVER_IO_ERROR": "1"}
                for i in range(o.cold + 1):
                    shutil.rmtree(tgt, ignore_errors=True); r = run(cmd, d, e, log)
                    if i: res.append(r)
                subprocess.run([e["CARGO_BUILD_RUSTC_WRAPPER"], "--stop-server"], env=e, capture_output=True)
            else:
                edit(f, None)
                for i in range(o.cold):
                    if kind != "check" or i or "dev" not in o.s.split(","): shutil.rmtree(tgt, ignore_errors=True)
                    else: shutil.rmtree(tgt, ignore_errors=True)
                    res.append(run(cmd, d, env, log))
            propres = [r for r in res if r[2] <= 15]; best = min(propres or res); pollue = not propres
            with open(out, "a") as g: g.write(json.dumps(dict(config=o.config, projet=p, scenario=s, mur=best[0], cpu=best[1], tous=res, pollue=pollue, autres=best[2], io=best[3], ram=best[4], ram1=best[5], gi=min(r[6] for r in res), quand=time.strftime("%F %T"))) + "\n")
            print(f"{o.config:14} {p:6} {s:10} mur {best[0]:7.2f} s   cpu {best[1]:7.1f} s   {min(r[6] for r in res):7.1f} Gi   ram {best[4]:6d} Mo (un seul {best[5]:5d})   {[r[0] for r in res]}   autres {best[2]} % io {best[3]} %{'   POLLUÉ' if pollue else ''}", flush=True)
        if not o.keep: shutil.rmtree(f"{R}/target/{o.config}/{p}", ignore_errors=True)
main()
