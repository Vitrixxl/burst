"""partage.py : ce qu'un magasin commun rendrait à un projet après les autres, d'après les graphes de Cargo (rien n'est compilé). Une unité est reprise si elle, ses options et toutes ses dépendances sont pareilles."""
import collections, hashlib, json, os, re, subprocess, sys
R = os.path.expanduser("~/.cache/rustc-rapide"); W = R + "/neuf"; P = json.load(open(R + "/projets.json")); noms = list(P)
def graphe(p, mode):
    env = {**os.environ, "RUSTC_BOOTSTRAP": "1", "RUSTC": R + "/tc/uni-v8/bin/rustc", "CARGO_NET_OFFLINE": "true", "CARGO_BUILD_RUSTC_WRAPPER": "", "CARGO_TARGET_DIR": "/dev/shm/partage-t"}
    q = subprocess.run([R + "/tc/uni-v8/bin/cargo", *mode.split(), "--unit-graph", "-Zunstable-options"], cwd=f"{R}/bench/{P[p]['dir']}", env=env, capture_output=True, text=True); assert q.returncode == 0, q.stderr[-500:]; return json.loads(q.stdout)["units"]
def cles(U, regle):
    """clé de chaque unité du registre, ou None"""
    memo = {}; hote = set()
    def marque(i):
        if i in hote: return
        hote.add(i); [marque(d["index"]) for d in U[i]["dependencies"]]
    for i, u in enumerate(U):
        if u["target"]["kind"][0] in ("proc-macro", "custom-build"): marque(i)
    def cle(i):
        if i in memo: return memo[i]
        memo[i] = None; u = U[i]
        if "registry+" not in u["pkg_id"] and "git+" not in u["pkg_id"]: return None
        D = []
        for d in u["dependencies"]:
            k = cle(d["index"])
            if k is None: return None
            D.append((d["extern_crate_name"], k))
        p = dict(u["profile"]); [p.pop(k, None) for k in ("name", "incremental")]; lie = u["target"]["kind"][0] in ("proc-macro", "custom-build", "cdylib") and u["mode"] == "build"
        regle(p, u, lie, i in hote); memo[i] = hashlib.md5(json.dumps([u["pkg_id"], u["target"]["name"], u["target"]["kind"], u["mode"], sorted(u["features"]), p, sorted(D)], sort_keys=True).encode()).hexdigest(); return memo[i]
    return [cle(i) for i in range(len(U))]
def rien(p, u, lie, hote): pass
def utile(p, u, lie, hote):
    """sans ce qui ne change pas le résultat : strip quand rien n'est lié ; les infos de debug quand il n'y a pas de code ; et strip d'une macro ou d'un script sans infos de debug"""
    if not lie or p.get("debuginfo") in (0, None, "none"): p["strip"] = None
    if u["mode"] == "check": p["debuginfo"] = None; p["strip"] = None; p["split_debuginfo"] = None
    if p.get("debuginfo") in (0, "none"): p["debuginfo"] = None
def hote_pareil(p, u, lie, hote):
    """et les macros, scripts et leurs dépendances compilés sans optimisation partout"""
    utile(p, u, lie, hote)
    if hote: p["opt_level"] = "0"; p["codegen_units"] = None
COUT = collections.defaultdict(list)
for r in json.load(open(f"{W}/res/uni-v8-hub-check-s2.json"))["rustc"]:
    if "lien" not in r["sorte"]: COUT[r["nom"], "check" in r["sorte"]].append(r["cpu"])
def cout(u): L = COUT.get((u["target"]["name"].replace("-", "_"), u["mode"] == "check")); return sum(L) / len(L) if L else 0
for mode in ("check", "build", "build --release"):
    G = {p: graphe(p, mode) for p in noms}; print("==", mode)
    for nr, regle in (("aujourd'hui", rien), ("sans ce qui ne change rien", utile), ("+ macros sans optimisation partout", hote_pareil)):
        K = {p: cles(G[p], regle) for p in noms}; l = []
        for p in noms:
            autres = {k for q in noms if q != p for k in K[q] if k}; n = sum(1 for k in K[p] if k); r = sum(1 for k in K[p] if k in autres); l.append(f"{p} {r}/{n}")
        c = sum(cout(u) for u in G["hub"]); autres = {k for q in noms if q != "hub" for k in K["hub"] if 0} | {k for q in noms if q != "hub" for k in K[q] if k}; e = sum(cout(u) for u, k in zip(G["hub"], K["hub"]) if k in autres); print(f"  {nr:38} " + "   ".join(l) + (f"   | hub : {e:.0f} des {c:.0f} s de CPU évitées" if mode == "check" else ""))
