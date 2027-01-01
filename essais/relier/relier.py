#!/usr/bin/env python3
"""relier.py <chaîne> [-j N] [-k filtre] [--release] [--hasard N [--graine G]] : un exécutable relié sans être recompilé doit être, à l'octet près, celui
d'une recompilation. Tous les cas de coupure.py, plus les siens, sur le même espace de travail avec d'autres exécutables : un second programme (avec un
avertissement, et un éditeur de liens qui se plaint), un exemple, un essai d'intégration, les essais unitaires de chaque crate, une cdylib, du C.

Pour chaque modification : build, modification, build, puis
  1. sorties des programmes et messages comparés à ceux d'un build à froid, ailleurs ;
  2. un build de plus ne fait rien et répète les mêmes messages ;
  3. toutes les sources touchées : tout est recompilé, et chaque programme doit être le même fichier ;
  4. un build à froid, au même endroit : même chose ;
  5. la modification défaite, les programmes sont ceux du début, à l'octet près.

Un programme peut avoir été corrigé au lieu d'être relié (`raccord`) : il fait la même chose que celui de l'éditeur de liens, sans être le même fichier. rustc fait alors
aussi l'autre, à côté de ce dont il se souvient, et échoue s'ils ne sont pas équivalents (RUSTC_RACCORD_CHECK). C'est cet autre qui est comparé à l'octet près ici, et c'est le
programme corrigé qui est lancé. `--sans-raccord` : comme avant."""
import argparse, concurrent.futures, glob, hashlib, json, os, random, re, shutil, subprocess, sys, tempfile, time
ICI = os.path.dirname(os.path.abspath(__file__)); R = os.path.dirname(os.path.dirname(ICI))
src = open(ICI + "/../coupure/coupure.py").read(); exec(src[src.index("L, I, F ="):src.index("a = argparse")])
P, Q = "prog/src/bin/autre.rs", "prog/src/main.rs"
CAS.update({
 "C d'une bibliothèque native":   [("natif/src/natif.c", "return 12;", "return 13;")],
 "statique #[used] privée":       [(L, "marque-privA", "marque-privB")],
 "symbole no_mangle, corps":      [(L, "    31\n}", "    32\n}")],
 "symbole no_mangle ajouté":      [(L, None, '\n#[unsafe(no_mangle)]\npub extern "C" fn symbole_neuf() -> i32 {\n    5\n}\n')],
 "symbole no_mangle privé ajouté": [(L, None, '\n#[unsafe(no_mangle)]\nextern "C" fn symbole_neuf() -> i32 {\n    5\n}\n')],
 "statique #[used] ajoutée":      [(L, None, '\n#[used]\nstatic SECONDE: u32 = 77;\n')],
 "macro réexportée":              [("mac/src/lib.rs", "outil::valeur()", "(outil::valeur() * 3)")],
 "le programme lui-même":         [(P, "autre {}", "encore {}")],
 "le programme et une bibliothèque": [(P, "autre {}", "encore {}"), (L, "    x + 1\n}", "    x + 5\n}")],
 "attribut sur linker_messages":  [(P, "fn main() {", "#![warn(linker_messages)]\nfn main() {")],
 "corps qui panique":             [(L, "    x + 1\n}", "    if x > 1000 { panic!(\"trop\") }\n    x + 1\n}")],
 "thread_local":                  [(L, "    x + 1\n}", "    std::thread_local!(static C: std::cell::Cell<i32> = const { std::cell::Cell::new(4) });\n    x + C.get()\n}")],
 "bibliothèque du système en plus": [(L, "    x + 1\n}", "    #[link(name = \"m\")]\n    unsafe extern \"C\" { fn cbrt(x: f64) -> f64; }\n    x + unsafe { cbrt(27.0) } as i32\n}")],
 "symbole introuvable":           [(L, "    x + 1\n}", "    unsafe extern \"C\" { fn absente(x: i32) -> i32; }\n    x + unsafe { absente(1) }\n}")],
 "allocateur":                    [(L, None, "\n#[global_allocator]\nstatic A: std::alloc::System = std::alloc::System;\n")],
 "script de construction":        [("prog/build.rs", "outil::valeur()", "(outil::valeur() + 7)")],
 "argument d'édition de liens":   [("prog/build.rs", "nimporte", "autrechose")],
 "rien (date changée)":           [(L, "    x + 1\n}", "    x + 1\n}")],
})
ETAPES.update({
 "édition de liens ratée, corrigée": ["+symbole introuvable", "", "-symbole introuvable", "+corps privé"],
 "édition de liens ratée, défaite": ["+symbole introuvable", "", "-symbole introuvable"],
 "erreur, puis corps privé":        ["+erreur dans un corps privé", "", "-erreur dans un corps privé", "+corps privé"],
 # rustc plantait : le mode « relier seulement » ne lit pas les sources, et l'avertissement voulait montrer l'attribut
 "éditeur qui se plaint, réglé par attribut": ["+attribut sur linker_messages", "", "+corps privé"],
 "relié deux fois":                 ["+corps privé", "", "+corps public", "", "-corps privé"],
 "relié, puis recompilé, puis relié": ["+corps privé", "", "+le programme lui-même", "", "+corps public"],
 "bibliothèque seule, puis tout":   ["+corps privé", "-p bas", "+corps public", "-p haut"],
 "un programme sur deux":           ["+corps privé", "-p prog --bin autre", "+corps public"],
 "source changée pendant":          ["+corps privé", "", "+le programme lui-même"],
 "tué en reliant 1":                ["+corps privé", 0.5], "tué en reliant 2": ["+corps privé", 0.7], "tué en reliant 3": ["+corps privé", 0.9],
 "tué en reliant 4":                ["+corps privé", 1.1, 0.4], "tué en reliant 5": ["+corps public", 1.4, "+corps privé", 0.6],
 "sans suivi, relié":               ["+corps privé", "@0", "", "@1", "+corps public"],
 "déplacé":                         ["+corps privé", "", ">", "+corps public"],
 "copié":                           ["+corps privé", "", ">>", "+corps public"],
 "objets gardés disparus":          ["+corps privé", "", "x", "+corps public"],
 "objets gardés tronqués":          ["+corps privé", "", "t", "+corps public"],
})
# Ici, un build incrémental ne donne pas les octets d'un build à froid, même quand rien n'est relié. Ligne coupée : le 1.100.1 officiel aussi.
# global_asm! : la crate passe de Cranelift à LLVM, et garde ses morceaux inchangés faits par Cranelift.
FROID_CONNU = {"ligne coupée à longueur égale", "global_asm!", "global_asm! puis corps"}
# Ici, Cargo garde (l'officiel aussi) des crates dont le débogage cite l'ancien dossier : `autre` contient l'une d'elles.
DEPLACE = {"déplacé", "copié"}
# Au moins tant de programmes reliés sans être recompilés, sinon le mécanisme a perdu son intérêt sans que rien d'autre ne le dise (build de débogage, --all-targets).
AU_MOINS = {"corps privé": 10, "corps public": 10, "fermeture ajoutée, corps privé": 10, "deux fermetures, deux fichiers": 8, "statique #[used] privée": 10,
            "symbole no_mangle, corps": 10, "C d'une bibliothèque native": 6, "relié deux fois": 10, "macro exportée": 7}
a = argparse.ArgumentParser(); a.add_argument("chaine"); a.add_argument("-j", type=int, default=3); a.add_argument("-k", default="")
a.add_argument("--release", action="store_true"); a.add_argument("--hasard", type=int); a.add_argument("--graine", type=int, default=1); a.add_argument("--garde", action="store_true")
a.add_argument("--siens", action="store_true", help="seulement les cas qui ne sont pas dans coupure.py"); a.add_argument("--llvm", action="store_true"); a.add_argument("--sans-inc", action="store_true"); a.add_argument("--bfd", action="store_true"); a.add_argument("--sans-raccord", action="store_true")
o = a.parse_args(); T = f"{R}/tc/{o.chaine}/bin"
if o.siens:
    d = {}; exec(src[src.index("L, I, F ="):src.index("a = argparse")], d)
    for x in d["CAS"]: SIENS = [k for k in [*CAS, *ETAPES] if k not in d["CAS"] and k not in d["ETAPES"]]
ENV = {k: v for k, v in os.environ.items() if not k.startswith(("CARGO", "RUST"))}
ENV.update(CARGO_BUILD_RUSTC_WRAPPER="", RUSTC=f"{T}/rustc", CARGO_NET_OFFLINE="true", CARGO_TERM_COLOR="never", RUSTFLAGS="-Clinker-features=-lld", CARGO_BUILD_JOBS="4", CARGO_LOG="cargo::compiler::relink=debug")
if o.llvm: ENV["RUSTC_DEV_BACKEND"] = "llvm"
if o.sans_inc: ENV["CARGO_INCREMENTAL"] = "0"
if o.bfd: ENV["CARGO_TARGET_X86_64_UNKNOWN_LINUX_GNU_LINKER"] = "cc"
ENV.update(CARGO_RACCORD="0") if o.sans_raccord else ENV.update(RUSTC_RACCORD_CHECK="1")
RACCORDS = {}
PROFIL = ["--release"] if o.release else []

class Espace:
    def __init__(s, nom):
        s.d = tempfile.mkdtemp(prefix="relier-", dir=R + "/target"); s.w = s.d + "/w"; shutil.copytree(ICI + "/modele", s.w); s.nom = nom; s.saute = True; s.orig = {}; s.connu = False
        for f in glob.glob(s.w + "/**", recursive=True):
            if os.path.isfile(f): s.orig[os.path.relpath(f, s.w)] = open(f).read()
    def lit(s, f): return open(f"{s.w}/{f}").read()
    def ecrit(s, f, t): open(f"{s.w}/{f}", "w").write(t)
    def modifie(s, edits, sens=1):
        for f, x, y in edits if sens > 0 else reversed(edits):
            t = s.lit(f)
            if x is None: t = t + y if sens > 0 else t.replace(y, "", 1)
            else:
                x, y = (x, y) if sens > 0 else (y, x)
                if y == "" or x == "": t = s.orig[f] if sens < 0 else t.replace(x, y, 1)
                else: assert t.count(x) >= 1, (s.nom, f, x); t = t.replace(x, y, 1)
            s.ecrit(f, t)
    def propre(s, t):
        t = re.sub(r"thread '(.*?)' \(\d+\)", r"thread '\1'", t.replace(s.w, "/W")); t = re.sub(r"finished in [\d.]+s", "finished", t)
        # la commande d'édition de liens cite des noms tirés au hasard et le dossier de la cible
        t = re.sub(r"rustc[A-Za-z0-9]{6}/", "rustcXXXXXX/", t.replace(s.d, "/D")); t = re.sub(r"\.[0-9a-z]{7}\.rcgu", ".XXXXXXX.rcgu", t); return re.sub(r"/D/[a-z.]+/", "/D/cible/", t)
    def cargo(s, cible, quoi="build", saute=True, plus=(), tue=None, dates=False):
        env = dict(ENV, CARGO_TARGET_DIR=f"{s.d}/{cible}", CARGO_RACCORD_LOG=f"{s.d}/journal", **({"CARGO_CONTENT": "0"} if dates else {}), **({} if saute and s.saute else {"CARGO_SPARE_UNITS": "0"}))
        tout = ["--all-targets"] if not any(p in ("--bin", "-p") for p in plus) and quoi != "test" else []
        t = time.monotonic(); cmd = [f"{T}/cargo", quoi, "--message-format=json", *PROFIL, *tout, *plus]
        if tue is not None:
            p = subprocess.Popen(cmd, cwd=s.w, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
            try: p.wait(tue)
            except subprocess.TimeoutExpired: os.killpg(p.pid, 9); p.wait()
            return
        r = subprocess.run(cmd, cwd=s.w, env=env, capture_output=True, text=True); dt = time.monotonic() - t; faites, mess, prog = [], [], {}
        for l in r.stdout.splitlines():
            if not l.startswith("{"): continue
            m = json.loads(l)
            if m["reason"] == "compiler-artifact":
                n = m["target"]["name"] + (" (essais)" if m["profile"]["test"] else ""); e = m["executable"] or next((f for f in m["filenames"] if f.endswith(".so") and m["target"]["kind"] == ["cdylib"]), None)
                if m["target"]["kind"] == ["custom-build"]: n, e = m["package_id"].split("/")[-1].split("#")[0] + " (construction)", m["filenames"][0]
                if e: prog[n] = e
                if not m["fresh"]: faites.append(n)
            if m["reason"] == "compiler-message": mess.append(s.propre(m["message"]["rendered"]))
        if "raccord: " in r.stdout + r.stderr: raise Exception("RACCORD FAUX\n" + "\n".join(re.findall(r"raccord: [^\"]{0,900}", r.stdout + r.stderr)[:1]))
        if "internal compiler error" in r.stderr + r.stdout or re.search("panicked at.*(cargo|compiler)/", r.stderr): open(f"/tmp/ice-relier-{os.getpid()}-{time.time():.0f}.txt", "w").write(r.stderr + "".join(mess)); raise Exception("ICE\n" + (r.stderr + "".join(mess))[-3000:])
        relies = len(re.findall("linked again: ", r.stderr)); refus = re.findall("refused: .*", r.stderr); err = "\n".join(l for l in r.stderr.splitlines() if "cargo::compiler" not in l)
        return dict(code=r.returncode, faites=sorted(faites), mess=sorted(mess), dt=dt, err=err, prog=prog, relies=relies, refus=refus)
    def lance(s, prog):
        res = []
        for n, p in sorted(prog.items()):
            if p.endswith(".so") or "construction" in n: continue
            r = subprocess.run([p] + (["--nocapture", "--test-threads=1"] if "essais" in n else []), cwd=s.w + "/prog", capture_output=True, text=True, env={"RUST_BACKTRACE": "0"})
            res.append(s.propre(f"== {n} : code {r.returncode}\n{r.stdout}\n=== err\n{r.stderr}"))
        return "\n".join(res)
    def octets(s, prog):
        """ce que l'éditeur de liens a fait de chaque programme, ou aurait fait"""
        usuels = {os.stat(f[:-5] + "program").st_ino: f for f in glob.glob(s.d + "/inc/**/raccord-*/usual", recursive=True) if os.path.exists(f[:-5] + "program")}; r = {}
        for n, p in prog.items():
            t = open(p, "rb").read(); u = usuels.get(os.stat(p).st_ino)
            if u: t = open(u, "rb").read(); assert b"raccord_space" not in t, (n, "de la place dans le programme usuel")
            else: assert b"raccord_space" not in t, (n, "corrigé, et pas comparé")
            r[n] = hashlib.md5(t).hexdigest()
        return r
    def raccords(s):
        j = open(s.d + "/journal").read() if os.path.exists(s.d + "/journal") else ""; return [len(re.findall(rf"^[^\n]*\t{x}\t", j, re.M)) for x in ("patched", "linked", "same")]
    def en_place(s, etape, inc, froid=True):
        """tous les programmes, contre une recompilation au même endroit"""
        avant = s.octets(inc["prog"]); pb = []; s.refaits = inc["faites"]
        def compare(quoi, r):
            if r["code"]: pb.append(f"{etape} : {quoi} rate\n{r['err'][-1500:]}"); return
            if r["relies"]: pb.append(f"{etape} : {quoi} : {r['relies']} reliés seulement")
            if r["mess"] != inc["mess"]: pb.append(f"{etape} : {quoi} : autres messages\n--- avant\n{''.join(inc['mess'])}\n--- après\n{''.join(r['mess'])}")
            x = s.octets(r["prog"]); d = [n for n in {**x, **avant} if x.get(n) != avant.get(n)]
            if s.nom in DEPLACE: d = [n for n in d if n in s.refaits and n != "autre"]
            if d and "froid" in quoi and s.nom in FROID_CONNU and not r["code"]: s.connu = True; return
            if d: pb.append(f"{etape} : {quoi} : programmes différents : {d}")
        for f in glob.glob(s.w + "/*/**/*.rs", recursive=True): os.utime(f)
        # Depuis que Cargo compare le contenu, une date neuve ne suffit plus : sans CARGO_CONTENT=0, chaque programme serait comparé à lui-même
        r = s.cargo("inc", dates=True); compare("tout recompilé", r); oublies = sorted(set(r["prog"]) - set(r["faites"]))
        if oublies and not r["code"]: pb.append(f"{etape} : rien n'est prouvé, pas recompilés : {oublies}")
        if froid:
            os.rename(s.d + "/inc", s.d + "/garde"); compare("à froid au même endroit", s.cargo("inc")); shutil.rmtree(s.d + "/inc"); os.rename(s.d + "/garde", s.d + "/inc")
        return pb
    def compare(s, etape):
        inc = s.cargo("inc"); froid = s.cargo("froid", saute=False); pb = []
        if inc["code"] != froid["code"]: pb.append(f"{etape} : code {inc['code']} au lieu de {froid['code']}\n{inc['err'][-1500:]}")
        if inc["mess"] != froid["mess"] and not (inc["code"] and froid["code"]): pb.append(f"{etape} : messages différents\n--- incrémental\n{''.join(inc['mess'])}\n--- à froid\n{''.join(froid['mess'])}")
        if inc["code"] == 0 == froid["code"]:
            x, y = s.lance(inc["prog"]), s.lance(froid["prog"])
            if x != y: pb.append(f"{etape} : un programme diffère\n" + "\n".join(f"  {p}\n  {q}  <- à froid" for p, q in zip(x.splitlines(), y.splitlines()) if p != q))
        shutil.rmtree(f"{s.d}/froid", ignore_errors=True)
        return inc, pb
    def etape(s, e):
        gardes = lambda: [f for f in glob.glob(s.d + "/inc/**/link-*/*", recursive=True) if f.endswith(".o")]
        if isinstance(e, float): s.cargo("inc", tue=e)
        elif e[:1] == "@": s.saute = e == "@1"
        elif e == "x": [os.remove(f) for f in gardes()[::2]]
        elif e == "t": [shutil.rmtree(d) or os.mkdir(d) for d in glob.glob(s.d + "/inc/**/link-*", recursive=True)]
        elif e in (">", ">>"):  # tout l'espace, déplacé ou copié ; ce qui reste à l'ancienne place n'est plus bon
            d = s.d + "x"; subprocess.run(["cp", "-a", s.d, d], check=True)
            if e == ">": shutil.rmtree(s.d)
            else:
                for f in glob.glob(s.d + "/inc/**/*.rlib", recursive=True): open(f, "wb").write(b"perime")
                s.vieux = s.d
            s.w = s.w.replace(s.d, d); s.d = d
        elif e[:1] in ("+", "-") and e[1:] in CAS: s.modifie(CAS[e[1:]], 1 if e[0] == "+" else -1)
        else: return s.cargo("inc", plus=e.split())

def cas(nom):
    s = Espace(nom); etapes = ETAPES.get(nom); edits = CAS[nom] if not etapes else []; pb = []; s.vieux = None
    try:
        r = s.cargo("inc"); assert r["code"] == 0, r["err"] + "".join(r["mess"]); depart = s.octets(r["prog"]); sorties = s.lance(r["prog"])
        s.modifie(edits)
        for e in etapes or (): s.etape(e)
        inc, p = s.compare("modifiée"); pb += p; change = ""
        if inc["code"] == 0:
            change = "sortie changée" if s.lance(inc["prog"]) != sorties else "même sortie"
            vide = s.cargo("inc")
            if vide["faites"]: pb.append(f"un build de plus refait {vide['faites']}")
            if vide["mess"] != inc["mess"]: pb.append(f"un build de plus : autres messages\n{''.join(inc['mess'])}\n--- puis\n{''.join(vide['mess'])}")
            pb += s.en_place("modifiée", inc)
        for f, t in s.orig.items():
            if s.lit(f) != t: s.ecrit(f, t)
        r = s.cargo("inc")
        if r["code"] != 0: pb.append("défaite : ne se compile plus\n" + r["err"][-1500:])
        elif nom not in ("déplacé", "copié") and s.octets(r["prog"]) != depart: pb.append(f"défaite : programmes différents de ceux du début : {[n for n, h in s.octets(r['prog']).items() if h != depart.get(n)]}")
        elif (fin := s.lance(r["prog"])) != sorties: pb.append("défaite : les programmes ne disent plus la même chose\n" + "\n".join(f"  {p}\n  {q}  <- au début" for p, q in zip(fin.splitlines(), sorties.splitlines()) if p != q)[:900])
        if not o.release and inc["relies"] < AU_MOINS.get(nom, 0): pb.append(f"{inc['relies']} programmes reliés sans être recompilés, au lieu de {AU_MOINS[nom]} au moins")
        return nom, inc, r, change + (" ; écart à froid connu" if s.connu else ""), pb
    except Exception as e:
        return nom, dict(faites=[], dt=0, relies=0, prog={}, refus=[]), dict(relies=0), "", pb + [f"{type(e).__name__} : {e}"]
    finally:
        RACCORDS[nom] = s.raccords()
        if not o.garde: shutil.rmtree(s.d, ignore_errors=True); s.vieux and shutil.rmtree(s.vieux, ignore_errors=True)

def hasard(graine):
    g = random.Random(graine); s = Espace(f"hasard {graine}"); faits, pb, n, rel, tot = [], [], 0, 0, 0
    noms = [k for k, v in CAS.items() if all(x and y for _, x, y in v) and "erreur" not in k and "non traitée" not in k and "introuvable" not in k]
    simples = ["corps privé", "corps public", "statique", "symbole no_mangle, corps", "statique #[used] privée", "C d'une bibliothèque native", "async fn cachée", "crate du milieu, corps"]
    try:
        s.cargo("inc")
        for pas in range(o.hasard):
            for _ in range(g.choice((1, 1, 2, 3))):
                nom = g.choice(noms if g.random() < .5 else simples); sens = -1 if nom in faits else 1
                if all(s.lit(f).count(x if sens > 0 else y) >= 1 for f, x, y in CAS[nom]):
                    garde = {f: s.lit(f) for f, _, _ in CAS[nom]}
                    try: s.modifie(CAS[nom], sens); (faits.append if sens > 0 else faits.remove)(nom)
                    except AssertionError: [s.ecrit(f, t) for f, t in garde.items()]
            if g.random() < .25: s.cargo("inc", tue=g.random() * 2)
            if g.random() < .2: s.cargo("inc", plus=g.choice(("-p bas", "-p haut", "-p prog --bin autre", "-p cote")).split())
            inc, p = s.compare(f"pas {pas} {faits}"); pb += p; n += 1; rel += inc["relies"]; tot += len([x for x in inc["faites"] if x in inc["prog"]])
            if not p and inc["code"] == 0: pb += s.en_place(f"pas {pas} {faits}", inc, froid=pas % 3 == 2)
            if pb: break
        return s.nom, n, rel, tot, pb
    except Exception as e: return s.nom, n, rel, tot, pb + [f"{type(e).__name__} : {e}"]
    finally:
        RACCORDS[s.nom] = s.raccords()
        if not o.garde: shutil.rmtree(s.d, ignore_errors=True)

mauvais = 0; R1 = R2 = 0
with concurrent.futures.ThreadPoolExecutor(o.j) as ex:
    if o.hasard:
        for nom, n, rel, tot, pb in ex.map(hasard, range(o.graine, o.graine + o.j)):
            print(f"{nom} : {n} pas, {rel} programmes reliés sans être recompilés sur {tot} refaits", "OK" if not pb else "\n".join(["ÉCHEC", *pb]), flush=True); mauvais += bool(pb)
    else:
        noms = [n for n in (SIENS if o.siens else [*CAS, *ETAPES]) if o.k in n]
        for nom, inc, retour, change, pb in ex.map(cas, noms):
            progs = [x for x in inc["faites"] if x in inc["prog"]]; R1 += inc["relies"]; R2 += len(progs)
            print(f"{nom:46} {inc['relies']:2} reliés sur {len(progs):2} refaits ({len(inc['prog'])} en tout) ; retour {retour['relies']:2} ; {change}{'  REFUS ' + str(len(inc['refus'])) if inc['refus'] else ''}", flush=True)
            for p in pb: print("   ÉCHEC", p.replace("\n", "\n      ")[:2500], flush=True)
            mauvais += bool(pb)
        print(f"{len(noms)} cas, {R1} programmes reliés sans être recompilés sur {R2} refaits, {mauvais} en échec")
print("raccord : {} programmes corrigés, {} reliés en entier, {} comparés à celui de l'éditeur de liens".format(*map(sum, zip(*RACCORDS.values())))); sys.exit(bool(mauvais))
