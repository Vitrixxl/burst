#!/usr/bin/env python3
"""mesure.py <projet> <chaîne> [-s scénarios] [-n N] [-q build|check|release] : un dossier neuf (cible vide), sur une copie du projet.
  sccache : sccache déjà rempli, sans magasin (ce qu'a l'utilisateur)    magasin : magasin déjà plein, sans sccache
  contexte : magasin plein, mais une variable d'environnement jamais vue : les scripts sont relancés et comparés
  froid   : ni l'un ni l'autre, sans magasin    froid-magasin : magasin vide    les-deux : magasin plein, sccache aussi    nul : rien à faire
Temps, CPU, instructions (compte) et pointe de RAM propre de tous les processus (photo toutes les 20 ms)."""
import argparse, json, os, re, shutil, subprocess, sys, threading, time
R = os.path.expanduser("~/.cache/rustc-rapide"); A = argparse.ArgumentParser(); A.add_argument("--nom", default=""); A.add_argument("projet"); A.add_argument("chaine"); A.add_argument("-s", default="sccache,magasin"); A.add_argument("-n", type=int, default=2); A.add_argument("-q", default="build"); A.add_argument("--cargo", default="")
O = A.parse_args(); src = f"{R}/bench/{O.projet}"; T = f"{R}/target/mesure-{O.nom or O.chaine}-{O.projet}"; D = f"{T}/projet"; C = f"{R}/tc/{O.chaine}"
os.makedirs(T, exist_ok=True)
if not os.path.exists(D): subprocess.run(["cp", "-a", "--reflink=auto", src, D], check=True); shutil.rmtree(D + "/target", ignore_errors=True)
for v in os.listdir(R + "/bench"):  # les dossiers voisins dont le projet a besoin
    if v not in (O.projet, "projet", "cible") and not os.path.lexists(f"{T}/{v}"): os.symlink(f"{R}/bench/{v}", f"{T}/{v}")
cargo = O.cargo or C + "/bin/cargo"; cmd = [cargo, "build" if O.q == "release" else O.q] + (["--release"] if O.q == "release" else [])
SC = T + "/sccache"; MA = T + "/magasin"; W = os.path.expanduser("~/.local/bin/sccache")
base = {k: v for k, v in os.environ.items() if not k.startswith(("CARGO_", "RUST"))} | dict(CARGO_NET_OFFLINE="true", CARGO_TERM_COLOR="never", CARGO_BUILD_JOBS=os.environ.get("FILS", str(os.cpu_count())), RUSTC=C + "/bin/rustc", CARGO_TARGET_DIR=T + "/cible", CARGO_BUILD_RUSTC_WRAPPER="", CARGO_MAGASIN="0")
if O.chaine == "base": base["LD_LIBRARY_PATH"] = C + "/lib"
sc = dict(CARGO_BUILD_RUSTC_WRAPPER=W, SCCACHE_DIR=SC, SCCACHE_CACHE_SIZE="20G", SCCACHE_SERVER_UDS=T + "/sccache.sock", SCCACHE_IGNORE_SERVER_IO_ERROR="1", SCCACHE_IDLE_TIMEOUT="600")
def occupe():
    c = list(map(int, open("/proc/stat").readline().split()[1:9])); return (sum(c) - c[3] - c[4]) / os.sysconf("SC_CLK_TCK")
def ram(sid):
    t = 0
    for p in os.listdir("/proc"):
        if p.isdigit():
            try:
                if int(open(f"/proc/{p}/stat").read().rsplit(")", 1)[1].split()[3]) == sid: t += int(re.search(r"RssAnon:\s+(\d+)", open(f"/proc/{p}/status").read())[1])
            except (OSError, TypeError, IndexError): pass
    return t // 1024
def calme(attente=int(os.environ.get("CALME", 45))):
    """Attend que les autres laissent la machine tranquille : moins d'un cœur occupé pendant 3 s."""
    fin = time.monotonic() + attente
    while time.monotonic() < fin:
        a = occupe(); time.sleep(3)
        if occupe() - a < 3: return
def lance(env, vide=True, D=D):
    calme()
    if vide: shutil.rmtree(T + "/cible", ignore_errors=True)
    a = occupe(); t = time.monotonic(); q = subprocess.Popen([R + "/compte", *cmd], cwd=D, env=base | env, stdout=subprocess.DEVNULL, stderr=open(T + "/journal", "w+"), start_new_session=True); pic = [0]; fin = threading.Event()
    def sonde():
        while not fin.wait(0.02): pic[0] = max(pic[0], ram(q.pid))
    th = threading.Thread(target=sonde); th.start(); code = q.wait(); fin.set(); th.join(); s = open(T + "/journal").read()
    if code: sys.exit(f"ÉCHEC : {s[-2500:]}")
    g, mur, cpu = map(float, re.search(r"COMPTE ([\d.]+) Gi  mur ([\d.]+) s  cpu ([\d.]+)", s).groups()); autres = max(0, occupe() - a - cpu) / (time.monotonic() - t) / os.cpu_count()
    return dict(mur=mur, cpu=cpu, instr=g, ram=pic[0], autres=round(100 * autres), compiles=s.count("Compiling ") + s.count("Checking "))
def dit(nom, rs):
    m = min(rs, key=lambda r: r["mur"]); print(f"{O.nom or O.chaine:5} {O.projet:6} {O.q:7} {nom:14} mur {m['mur']:6.2f} s  cpu {m['cpu']:7.2f} s  {m['instr']:7.1f} G  ram {sorted(r['ram'] for r in rs)[len(rs)//2]:5d} Mo  {m['compiles']:3d} crates  tous {[r['mur'] for r in rs]}  autres {[r['autres'] for r in rs]} %", flush=True)
    open(R + "/logs/mesure-magasin.jsonl", "a").write(json.dumps(dict(chaine=O.chaine, projet=O.projet, quoi=O.q, scenario=nom, tous=rs, quand=time.strftime("%F %T"))) + "\n")
for s in O.s.split(","):
    if s == "sccache":
        if not os.path.exists(SC + f"/plein-{O.q}"): lance(sc); open(SC + f"/plein-{O.q}", "w")
        dit(s, [lance(sc) for _ in range(O.n)]); subprocess.run([W, "--stop-server"], env=base | sc, capture_output=True)
    elif s == "froid": dit(s, [lance({}) for _ in range(O.n)])
    elif s == "froid-magasin":
        rs = []
        for _ in range(O.n): shutil.rmtree(MA, ignore_errors=True); rs.append(lance(dict(CARGO_MAGASIN=MA)))
        dit(s, rs)
    elif s == "magasin": lance(dict(CARGO_MAGASIN=MA)); dit(s, [lance(dict(CARGO_MAGASIN=MA)) for _ in range(O.n)])
    elif s == "contexte": lance(dict(CARGO_MAGASIN=MA)); dit(s, [lance(dict(CARGO_MAGASIN=MA, SANS_RAPPORT=str(time.time()))) for _ in range(O.n)])
    elif s == "les-deux": lance(sc | dict(CARGO_MAGASIN=MA)); dit(s, [lance(sc | dict(CARGO_MAGASIN=MA)) for _ in range(O.n)]); subprocess.run([W, "--stop-server"], env=base | sc, capture_output=True)
    elif s == "worktree":  # un autre dossier à chaque fois, avec sa propre cible
        lance(dict(CARGO_MAGASIN=MA)); rs = []
        for i in range(O.n):
            w = f"{T}/w{int(time.time())}"; subprocess.run(["cp", "-a", "--reflink=auto", D, w], check=True); shutil.rmtree(w + "/target", ignore_errors=True); rs.append(lance(dict(CARGO_MAGASIN=MA, CARGO_TARGET_DIR=w + "/target"), False, w)); shutil.rmtree(w)
        dit(s, rs)
    elif s == "nettoye":  # cargo clean, puis build
        lance(dict(CARGO_MAGASIN=MA)); rs = []
        for i in range(O.n): subprocess.run([cargo, "clean"], cwd=D, env=base | dict(CARGO_MAGASIN=MA), check=True, capture_output=True); rs.append(lance(dict(CARGO_MAGASIN=MA), False))
        dit(s, rs)
    elif s == "nul": lance(dict(CARGO_MAGASIN=MA)); dit("nul", [lance(dict(CARGO_MAGASIN=MA), False) for _ in range(5)]); lance({}); dit("nul-sans", [lance({}, False) for _ in range(5)])
