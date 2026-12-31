#!/usr/bin/env python3
"""simule.py <trace.json> [cœurs] [--precoce check.json] : rejoue le graphe d'un build à froid (modèle fluide) et chiffre au mieux chaque piste.
Une unité = trois morceaux : jusqu'aux métadonnées précoces, jusqu'au .rmeta, jusqu'à la fin ; chacun a une durée et un nombre de cœurs."""
import json, sys, heapq
D = json.load(open(sys.argv[1])); N = int(sys.argv[2]) if len(sys.argv) > 2 and sys.argv[2].isdigit() else 12
CK = json.load(open(sys.argv[sys.argv.index("--precoce") + 1])) if "--precoce" in sys.argv else None
G = D["graphe"]["units"]; T = D["temps"]
def pv(pid):  # "registry+…#nom@ver" ou "path+file:///…/nom#ver"
    f = pid.rsplit("#", 1); n, _, v = f[1].rpartition("@"); return (n or f[0].rstrip("/").rsplit("/", 1)[-1], v)
def cible(t):
    k = t["kind"][0]; return {"custom-build": " build-script", "bin": f' bin "{t["name"]}"'}.get(k, "") if k in ("custom-build", "bin") else ""
def cle_t(u): return (u["name"], u["version"], "run" if u["mode"] == "run-custom-build" else "c", "bs" if "build" in u["target"] or "build script" in u["target"] else ("bin:" + u["target"].split('"')[1] if 'bin "' in u["target"] else "lib"), tuple(sorted(u["features"])))
def cle_g(u):
    n, v = pv(u["pkg_id"]); k = u["target"]["kind"][0]
    return (n, v, "run" if u["mode"] == "run-custom-build" else "c", "bs" if k == "custom-build" else ("bin:" + u["target"]["name"] if k == "bin" else "lib"), tuple(sorted(u["features"])))
tm = {}
for u in T: tm.setdefault(cle_t(u), []).append(u)
R = {}
for r in D["rustc"]: R.setdefault((r["pkg"], r["v"], r["nom"]), []).append(r)
def rustc_de(t, liste):  # l'appel de rustc qui a commencé au même moment
    c = [r for r in liste if r["pkg"] == t["name"] and r["v"] == t["version"]]
    return min(c, key=lambda r: abs(r["t"] - D["t0"] - t["start"]) + abs(r["d"] - t["duration"]), default=None)
U = []; manque = 0
for i, g in enumerate(G):
    k = cle_g(g); l = tm.get(k); kind = g["target"]["kind"][0]; mode = g["mode"]
    t = l.pop(0) if l else None
    if t is None: manque += 1; U.append(dict(nom=k[0], d=[0, 0, 0], c=[0, 0, 0], kind=kind, mode=mode, deps=g["dependencies"], libre=False)); continue
    r = None if mode == "run-custom-build" else rustc_de(t, D["rustc"]); d = t["duration"]; cpu = r["cpu"] if r else d
    lib = kind in ("lib", "rlib"); m = min(d, dict(t.get("sections") or []).get("frontend", dict(end=d))["end"]) if lib else d; U.append(dict(nom=k[0] + ("" if lib else ":" + kind) + (":run" if mode == "run-custom-build" else ""), start=t["start"], t=t, r=r, d=[0, m, d - m], cpu=cpu, kind=kind, mode=mode, deps=g["dependencies"], lib=lib, libre=True))
E = {}
if CK:  # part du temps jusqu'au .rmeta où sortirait l'interface
    for r in CK["rustc"]:
        if "metadata" in r["art"]: E.setdefault((r["pkg"], r["v"], r["nom"]), r["art"]["metadata"])
for u in U:
    if not u["libre"]: continue
    r = u["r"]; m = u["d"][1]; e = m
    if r and CK and u["lib"]:
        x = E.get((r["pkg"], r["v"], r["nom"]))
        if x: e = min(m, x)
    u["d"] = [e, m - e, u["d"][2]]; tot = sum(u["d"]) or 1; p = u["cpu"] / tot
    # le frontal n'occupe que ses fils ; le reste du CPU est dans la fin
    fin = u["d"][2]; front = u["d"][0] + u["d"][1]; pf = min(p, 1.0) if fin > .05 else p
    u["c"] = [pf, pf, max(.2, (u["cpu"] - pf * front) / fin) if fin > .001 else 1]
n = len(U)
def simule(N, precoce=False, prio="chaine", slots=None, attente=True, infini=False, coef=1.0, sans_lien=False):
    """precoce : les dépendants partent sur l'interface ; ils attendent la queue (fin du .rmeta) de toutes leurs dépendances avant de générer du code"""
    slots = slots or N; deps = [[] for _ in U]; trans = [set() for _ in U]; lien = lambda u: u["kind"] in ("bin", "proc-macro", "custom-build", "cdylib", "dylib") and u["mode"] != "run-custom-build"
    ordre = topo()
    for i in ordre:
        for d in U[i]["deps"]:
            j = d["index"]; trans[i] |= {j} | trans[j]
    for i in ordre:
        u = U[i]
        for d in U[i]["deps"]:
            j = d["index"]; v = U[j]
            if u["mode"] == "run-custom-build" or lien(u) or not v.get("lib"): deps[i].append((j, 3))
            else: deps[i].append((j, 1 if precoce else 2))
        if lien(u): deps[i] += [(j, 3) for j in trans[i] if U[j].get("lib")]
        deps[i] = list({(j, k) for j, k in deps[i]})
    suiv = [[] for _ in U]
    for i in range(n):
        for j, k in deps[i]: suiv[j].append((i, k))
    ch = [0.0] * n
    for i in reversed(ordre):
        d = U[i]["d"]; ch[i] = max([sum(d)] + [sum(d[:k]) + ch[s] for s, k in suiv[i]])
    borne = max(ch); 
    fait = [0] * n; reste = [len(deps[i]) for i in range(n)]; pret = [i for i in range(n) if not reste[i]]; actifs = {}; t = 0.0; debut = [0] * n; fin = [0] * n; occupe = 0.0; bloque = {}
    def cle(i): return {"chaine": -ch[i], "mesure": U[i].get("start", 0)}[prio]
    def libere(i, k):
        for s, kk in suiv[i]:
            if kk == k:
                reste[s] -= 1
                if not reste[s]: pret.append(s)
    def queue_prete(i): return all(fait[j] >= 2 for j in trans[i] if U[j].get("lib"))
    while pret or actifs:
        pret.sort(key=cle)
        while pret and (infini or len([a for a in actifs if a not in bloque]) < slots):
            i = pret.pop(0); actifs[i] = [0, U[i]["d"][0]]; debut[i] = t
        # morceaux vides
        bouge = True
        while bouge:
            bouge = False
            for i in list(actifs):
                k, r = actifs[i]
                if r <= 1e-9:
                    if k == 0 and precoce and U[i].get("lib") and False: pass
                    if k == 1 and precoce and attente and not queue_prete(i): bloque[i] = 1; continue
                    bloque.pop(i, None); fait[i] = k + 1; libere(i, k + 1); bouge = True
                    if k == 2: del actifs[i]; fin[i] = t
                    else: actifs[i] = [k + 1, U[i]["d"][k + 1]]
        if pret and (infini or len([a for a in actifs if a not in bloque]) < slots): continue
        marche = [i for i in actifs if i not in bloque]
        if not marche:
            if actifs: raise SystemExit("bloqué")
            continue
        dem = sum(U[i]["c"][actifs[i][0]] for i in marche); v = 1.0 if infini else min(1.0, N / dem) if dem else 1.0
        dt = min(actifs[i][1] for i in marche) / v; t += dt; occupe += dt * v * dem
        for i in marche: actifs[i][1] -= dt * v
    der = max(range(n), key=lambda i: fin[i]); return t, borne, occupe / t if t else 0, debut, fin, ch
def topo():
    vu = [0] * n; o = []
    sys.setrecursionlimit(10000)
    def v(i):
        if vu[i]: return
        vu[i] = 1
        for d in U[i]["deps"]: v(d["index"])
        o.append(i)
    for i in range(n): v(i)
    return o
if __name__ == "__main__":
    print(f"{D['projet']} sur {D['chaine']} : mesuré {D['fin']:.1f} s ; {n} unités, {manque} sans temps ; CPU {sum(r['cpu'] for r in D['rustc']):.0f} s")
    for nom, kw in [("tel quel", {}), ("ordre mesuré", dict(prio="mesure")), ("cœurs sans limite", dict(infini=True))] + ([("précoce", dict(precoce=True)), ("précoce, sans attendre la queue", dict(precoce=True, attente=False)), ("précoce, cœurs sans limite", dict(precoce=True, infini=True))] if CK else []):
        t, b, o, de, fi, ch = simule(N, **kw); print(f"  {nom:34} {t:6.1f} s   chaîne la plus longue {b:5.1f} s   {o:4.1f} cœurs")
    t, b, o, de, fi, ch = simule(N); i = max(range(n), key=lambda i: ch[i]); print("chaîne :")
    c = []; suiv = {}
    while i is not None:
        c.append(f"{U[i]['nom']} ({U[i]['d'][0]+U[i]['d'][1]:.2f}+{U[i]['d'][2]:.2f})"); lien = None
        cand = [(ch[s], s) for s in range(n) if any(d["index"] == i for d in U[s]["deps"])]; i = max(cand)[1] if cand else None
    print("  " + " -> ".join(c))
