#!/usr/bin/env python3
"""profc.py <capture.json> <fichier> [VAR=…] : cache des unités rempli, une constante changée deux fois, puis le profil de rustc seul : temps propre par sorte de travail, et unités les plus longues. Un seul fil pour le frontal"""
import glob, json, os, re, shutil, subprocess, sys
P = os.path.expanduser("~/.cache/rustc-partage"); c = json.load(open(sys.argv[1])); f = c["cwd"] + "/" + sys.argv[2]; v = dict(x.split("=", 1) for x in sys.argv[3:]); d = "/tmp/profc-%d" % os.getpid(); a = list(c["args"]); a[a.index("--out-dir") + 1] = d + "/out"; os.makedirs(d + "/out"); o = open(f).read(); m = re.search(r"\n(?:pub(?:\([a-z]+\))? )?(?:async )?fn [^\n;]*\{\n", o); q = m.end() - 1
env = {k: x for k, x in c["env"].items() if k not in ("RUSTC_WRAPPER", "CAPTURE", "CARGO_MAKEFLAGS", "MAKEFLAGS", "MFLAGS")}; env.update(RUSTC_BOOTSTRAP="1", RUSTC_MODULE_CACHE=d + "/cache", RUSTC_JOBS_FRONTEND="1", **v)
def go(k, *p):
    open(f, "w").write(o[:q] + f"\n    std::hint::black_box({k}u64);" + o[q:]); r = subprocess.run([P + "/outils/compte", "nice", "-n", "19", *a, *p], cwd=c["cwd"], env=env, capture_output=True, text=True); assert not r.returncode, r.stderr[-2000:]; print(k, re.findall(r"COMPTE.*", r.stderr)[0], flush=True)
try:
    go(77001); go(77002); go(77003, f"-Zself-profile={d}/p", "-Zself-profile-events=default,args"); g = glob.glob(d + "/p/*.mm_profdata")[0]; S = os.path.expanduser("~/.cache/rustc-rapide/summarize"); open(f, "w").write(o)
    t = subprocess.run([S, "summarize", g], capture_output=True, text=True).stdout.splitlines(); print("\n".join(l[:150] for l in t[:int(os.environ.get("N", "45"))]))
    j = subprocess.run([os.path.expanduser("~/.cache/rustc-rapide/crox"), g], capture_output=True, text=True, cwd=d) if os.path.exists(os.path.expanduser("~/.cache/rustc-rapide/crox")) else None
finally: open(f, "w").write(o); shutil.rmtree(d, ignore_errors=True)
