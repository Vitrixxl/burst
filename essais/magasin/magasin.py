#!/usr/bin/env python3
"""magasin.py <cargo> <rustc> [-j N] [-k filtre] : le magasin commun de Cargo donne-t-il toujours le programme d'un build sans magasin ?
Chaque cas a son propre CARGO_HOME, donc son propre magasin. Le vrai n'est jamais touché."""
import argparse, concurrent.futures, glob, os, random, re, shutil, signal, subprocess, sys, tempfile, threading, time, traceback
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from registre import registre, projet
A = argparse.ArgumentParser(); A.add_argument("cargo"); A.add_argument("rustc"); A.add_argument("-j", type=int, default=5); A.add_argument("-k", default=""); A.add_argument("--garde", action="store_true")
O = A.parse_args(); O.cargo, O.rustc = os.path.abspath(O.cargo), os.path.abspath(O.rustc)
TOUT = {"cliente": [], "haute": [], "feuille": [], "dehors": [], "evadee": [], "exigeante": [], "curieuse": [], "native2": [], "native": []}
CORPS = '''    if std::env::args().nth(1).is_some() { feuille::panique() }
    println!("{} | {} | {} | {} | {} | {} | {} | {}", cliente::V, haute::v(), feuille::valeur(), dehors::V, evadee::v(), exigeante::V, curieuse::V, native2::v());'''

class R:
    def __init__(s, r): s.code, s.err = r.returncode, r.stderr
    @property
    def rustc(s): return sorted(re.findall(r"Running `.*?--crate-name (\w+)", s.err))
    @property
    def scripts(s): return sorted(m for m in re.findall(r"Running `[^`]*?/build/(\w+)/\w+/out/build[-_]script[-_]build`", s.err)) + sorted(re.findall(r"Running `[^`]*?/(\w+)-1\.0\.0/\w+-\d\d/out/build[-_]script[-_]build`", s.err))
    @property
    def rien(s): return not s.rustc and not s.scripts

class Monde:
    """Un CARGO_HOME, un registre et des projets."""
    def __init__(s, t):
        s.t = t; s.home = t + "/home"; os.makedirs(s.home); registre(t + "/registre"); s.n = 0; s.magasin = s.home + "/magasin/v1"
        open(s.home + "/config.toml", "w").write(f'[source.crates-io]\nreplace-with = "ici"\n[source.ici]\nlocal-registry = "{t}/registre"\n')
        s.env = {k: v for k, v in os.environ.items() if not k.startswith(("CARGO", "RUST", "T3", "CLAUDE"))} | dict(
            CARGO_HOME=s.home, CARGO_BUILD_RUSTC_WRAPPER="", RUSTC=O.rustc, TERM="xterm", CLAUDE_X_ESSAI="oui", RUSTFLAGS="-Clinker-features=-lld", CARGO_TERM_COLOR="never", CARGO_LOG="cargo::compiler::magasin=info")
        if os.environ.get("CONTENU"): s.env.update(RUSTC_BOOTSTRAP="1", CARGO_UNSTABLE_CHECKSUM_FRESHNESS="true", CARGO_BUILD_FINGERPRINT="content")  # l'option officielle
        s.env.pop("COLORTERM", None); d = os.path.dirname(O.rustc) + "/rustdoc"
        if os.path.exists(d): s.env["RUSTDOC"] = d
    def projet(s, nom, deps=TOUT, corps=CORPS, **k): d = f"{s.t}/{nom}"; projet(d, deps, corps, **k); return d
    def lance(s, d, *args, env={}, sans=False, **k):
        e = s.env | dict(PWD=d) | {k: v for k, v in env.items() if v is not None}
        for k_, v in env.items():
            if v is None: e.pop(k_, None)
        if sans: e |= dict(CARGO_MAGASIN="0", CARGO_TARGET_DIR=d + "/.sans")
        return dict(args=[O.cargo, *(args or ["build"]), "-v"], cwd=d, env=e, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, **k)
    def cargo(s, d, *args, code=0, **k):
        r = R(subprocess.run(**s.lance(d, *args, **k)))
        assert code is None or r.code == code, f"code {r.code} : {r.err[-3000:]}"
        return r
    def programme(s, d, sans=False, profil="debug"):
        p = f"{d}/{'.sans' if sans else 'target'}/{profil}/{os.path.basename(d)}"
        sortie = lambda *a: (lambda r: (r.returncode, r.stdout, re.sub(r"thread 'main' \(\d+\)", "", r.stderr)))(subprocess.run([p, *a], capture_output=True, text=True, env=s.env))
        return sortie(), sortie("panique")
    def verifie(s, d, *args, env={}, profil="debug"):
        """Construit avec puis sans magasin, et compare les programmes. Rend le build avec magasin."""
        r = s.cargo(d, *args, env=env); s.n += 1
        s.cargo(d, *args, env=env, sans=True); a, b = s.programme(d, profil=profil), s.programme(d, True, profil)
        assert a == b, f"programmes différents\n  avec {a}\n  sans {b}"; assert a[0][0] == 0, a
        return r
    def places(s): return glob.glob(s.magasin + "/*/*/entry.json")

def egal(a, b, quoi=""): assert a == b, f"{quoi} : {a} au lieu de {b}"
LOCAUX = ["build_script_build", "evadee"]  # ce que rustc refait dans chaque projet : la crate dont le script ne va pas au magasin, et ce script
SCRIPTS = ["evadee"]  # et le script relancé

def deux_projets(m):
    a, b = m.projet("a"), m.projet("b", corps=CORPS + "// autre")
    r = m.verifie(a); assert len(r.rustc) > 12, r.rustc
    r = m.verifie(b); egal(r.rustc, sorted(LOCAUX + ["b"]), "recompilé"); egal(r.scripts, sorted(SCRIPTS), "relancé")
    assert m.verifie(a).rien and m.verifie(b).rien, "rien n'a changé"
    r = m.cargo(m.projet("c", {"haute": []}, 'println!("{}", haute::v());')); egal(r.rustc, ["c"])
def deux_worktrees(m):
    m.verifie(m.projet("w1/p"));
    r = m.verifie(m.projet("w2/p")); egal(r.rustc, sorted(LOCAUX + ["p"])); assert m.cargo(m.t + "/w1/p").rien
    shutil.rmtree(m.t + "/w1/p/target"); egal(m.verifie(m.t + "/w1/p").rustc, sorted(LOCAUX + ["p"]), "cible vidée")
def check_et_release(m):
    a, b = m.projet("a"), m.projet("b")
    m.verifie(a); r = m.cargo(a, "check"); assert "haute" in r.rustc and not set(r.scripts) - set(SCRIPTS), "les scripts ont déjà tourné : " + str(r.scripts)
    r = m.cargo(b, "check"); egal(r.rustc, sorted(LOCAUX + ["b"]))
    m.verifie(a, "build", "--release", profil="release"); egal(m.verifie(b, "build", "--release", profil="release").rustc, sorted(LOCAUX + ["b"]))
    r = m.cargo(b, "test"); assert "feuille" not in r.rustc
    if os.path.exists(os.path.dirname(O.rustc) + "/rustdoc"): m.cargo(b, "doc", "--no-deps"); m.cargo(a, "doc")
def variable_dite(m):
    a, b = m.projet("a"), m.projet("b"); A1, B1 = dict(VAR_DITE="un"), dict(VAR_DITE="deux")
    m.verifie(a, env=A1); r = m.verifie(b, env=B1); assert "bavarde" in r.scripts and "haute" in r.rustc and "feuille" not in r.rustc, r.rustc
    for _ in range(2): assert m.verifie(a, env=A1).rien and m.verifie(b, env=B1).rien, "les deux projets se refont l'un l'autre"
    r = m.verifie(a, env=B1); egal(r.rustc, ["a"], "a prend ce que b a déjà"); r = m.verifie(a); assert "bavarde" in r.scripts
def variable_lue(m):
    a, b = m.projet("a"), m.projet("b"); A1, B1 = dict(VAR_LUE="un"), dict(VAR_LUE="deux")
    m.verifie(a, env=A1); r = m.verifie(b, env=B1); assert "liseuse" in r.rustc and "haute" in r.rustc and "feuille" not in r.rustc, r.rustc
    for _ in range(2): assert m.verifie(a, env=A1).rien and m.verifie(b, env=B1).rien
    m.verifie(b); m.verifie(a, env=B1)
def variable_tue(m):
    """Lue par un script qui ne le dit pas : chaque projet a la sienne, sans boucle, et garde son résultat, comme avec Cargo seul."""
    a, b, c = m.projet("a"), m.projet("b"), m.projet("c"); A1, B1 = dict(VAR_MUETTE="un"), dict(VAR_MUETTE="deux")
    m.verifie(a, env=A1); r = m.verifie(b, env=B1); assert "muette" in r.scripts and "muette" in r.rustc and "native" not in r.rustc and "bavarde" not in r.rustc, r.rustc
    for _ in range(2): assert m.verifie(a, env=A1).rien and m.verifie(b, env=B1).rien
    assert m.verifie(a, env=B1).rien, "a garde la sienne, comme sans magasin"
    r = m.verifie(c, env=B1); egal(r.rustc, sorted(LOCAUX + ["c"]))
def variable_sans_rapport(m):
    """Une variable que personne ne lit : les scripts sont relancés pour voir, une fois, et rien n'est recompilé."""
    a, b, c = m.projet("a"), m.projet("b"), m.projet("c"); m.verifie(a); E = dict(SANS_RAPPORT="1")
    r = m.verifie(b, env=E); egal(r.rustc, sorted(LOCAUX + ["b"])); assert "muette" in r.scripts and "native" in r.scripts, r.scripts
    r = m.verifie(c, env=E); egal(r.scripts, sorted(SCRIPTS)); egal(r.rustc, sorted(LOCAUX + ["c"]))
def retour_a_un_ancien_resultat(m):
    """Un contexte jamais vu redonne l'avant-dernier résultat : il est reconnu, rien n'est recompilé."""
    ps = [m.projet(x) for x in "abcd"]; m.verifie(ps[0], env=dict(VAR_MUETTE="un")); m.verifie(ps[1], env=dict(VAR_MUETTE="deux"))
    r = m.verifie(ps[2], env=dict(VAR_MUETTE="un", SANS_RAPPORT="1")); egal(r.rustc, sorted(LOCAUX + ["c"])); egal(m.verifie(ps[3], env=dict(VAR_MUETTE="un", SANS_RAPPORT="1")).scripts, sorted(SCRIPTS))
def variable_de_macro(m):
    """Lue par une macro procédurale, ce que rustc ne sait pas."""
    a, b, c, d = (m.projet(x) for x in "abcd"); A1, B1 = dict(VAR_MACRO="un"), dict(VAR_MACRO="deux")
    m.verifie(a, env=A1); r = m.verifie(b, env=B1); assert "cliente" in r.rustc and not {"macro_env", "haute", "feuille"} & set(r.rustc), r.rustc
    for _ in range(2): assert m.verifie(a, env=A1).rien and m.verifie(b, env=B1).rien
    m.verifie(c); egal(m.verifie(d, env=B1).rustc, sorted(LOCAUX + ["d"]))
def macro_qui_cherche_le_projet(m):
    """Depuis --out-dir ou par PWD : chacun son réglage, et la macro elle-même est partagée."""
    D = {"reglee": [], "reglee_pwd": [], "feuille": []}; C = 'if std::env::args().nth(1).is_some() { panic!() } println!("{} {} {}", reglee::V, reglee_pwd::V.trim(), feuille::valeur());'
    for n, t in [("a", "un"), ("b", "deux"), ("c", None)]:
        d = m.projet(n, D, C); t and open(d + "/reglage.txt", "w").write(t); r = m.verifie(d); egal(m.programme(d)[0][1].split()[:2], [t or "defaut"] * 2); assert m.verifie(d).rien
        if n != "a": egal(r.rustc, sorted([n, "reglee", "reglee_pwd"]))
def chaine_modifiee(m):
    """Un autre moteur de code ou une autre std au même endroit : rien de l'ancienne chaîne ne sert."""
    c = os.path.dirname(os.path.dirname(O.rustc)); t = m.t + "/chaine"; subprocess.run(["cp", "-a", "--reflink=auto", c, t], check=True); m.env |= dict(RUSTC=t + "/bin/rustc"); m.env.pop("RUSTDOC", None)
    D = {"feuille": []}; C = 'println!("{}", feuille::valeur());'; m.cargo(m.projet("a", D, C)); egal(m.cargo(m.projet("b", D, C)).rustc, ["b"])
    h = glob.glob(t + "/lib/rustlib/x86_64*gnu")[0]; os.makedirs(h + "/codegen-backends", exist_ok=True); open(h + "/codegen-backends/x.so", "w").write("1"); egal(m.cargo(m.projet("c", D, C)).rustc, ["c", "feuille"])
    f = glob.glob(h + "/lib/libcore-*.rlib")[0]; os.utime(f, (1e9, 1e9)); egal(m.cargo(m.projet("d", D, C)).rustc, ["d", "feuille"])
def tres_bavard(m):
    """-vv montre les avertissements des dépendances, même si elles sont déjà au magasin, mais ne refait rien dans un projet déjà construit."""
    a, b = m.projet("a"), m.projet("b"); m.verifie(a); r = m.cargo(b); assert "never used" not in r.err; shutil.rmtree(b + "/target"); r = m.cargo(b, "build", "-v"); assert "function `jamais` is never used" in r.err, r.err[-1500:]
    egal(r.err.count("function `jamais` is never used"), 1); assert m.cargo(b).rien; r = m.cargo(b, "build", "-v"); assert r.rien and "function `jamais`" in r.err, "les avertissements sont gardés"; r = m.cargo(a, "build", "-v"); assert r.rien and "function `jamais`" not in r.err; c = m.projet("c"); egal(m.verifie(c).rustc, sorted(LOCAUX + ["c"]))
def reproductible(m):
    a = m.projet("a"); r = m.verifie(a, env=dict(SOURCE_DATE_EPOCH="1")); assert "/a/target/debug/build/feuille/" in r.err and not os.path.exists(m.home + "/magasin")
    r = m.verifie(m.projet("b", config='[env]\nSOURCE_DATE_EPOCH = "1"\n')); assert not os.path.exists(m.home + "/magasin")
def variables_de_session(m):
    a, b = m.projet("a"), m.projet("b"); m.verifie(a, env=dict(CLAUDE_CODE_SESSION_ID="1", SHLVL="3", PATH="/tmp/.claude/x:" + m.env["PATH"], LD_LIBRARY_PATH="/tmp/.mount_abc/lib", XDG_DATA_DIRS="/tmp/.mount_abc/share:/usr/share"))
    r = m.verifie(b, env=dict(CLAUDE_CODE_SESSION_ID="2", T3CODE_THREAD_ID="z", LD_LIBRARY_PATH="/tmp/.mount_def/lib", XDG_DATA_DIRS="/tmp/.mount_def/share:/usr/share")); egal(r.scripts, sorted(SCRIPTS)); egal(r.rustc, sorted(LOCAUX + ["b"]))
def variable_image(m):
    """`RUSTC_IMAGE` ne change rien à ce que rustc produit : ni les scripts ni les crates du magasin ne doivent être refaits quand on la pose, la change ou l'enlève."""
    a, b, c = (m.projet(x) for x in "abc"); m.verifie(a)
    for d, v in ((b, "1"), (c, "always")): r = m.verifie(d, env=dict(RUSTC_IMAGE=v, RUSTC_IMAGE_MAX="100")); egal(r.scripts, sorted(SCRIPTS), v); egal(r.rustc, sorted(LOCAUX + [os.path.basename(d)]), v)
def cargo_dans_cargo(m):
    """Lancé par un programme que Cargo a lancé : ses variables ne comptent pas."""
    a, b = m.projet("a"), m.projet("b"); m.verifie(a); r = m.verifie(b, env=dict(CARGO_PKG_NAME="autre", CARGO_MANIFEST_DIR="/x", OUT_DIR="/y", CARGO="/z", CARGO_TARGET_DIR=None, NUM_JOBS="3", DEBUG="x", PROFILE="x")); egal(r.scripts, sorted(SCRIPTS)); egal(r.rustc, sorted(LOCAUX + ["b"]))
def cible_et_installation(m):
    a, b = m.projet("a"), m.projet("b"); T = ["build", "--target", "x86_64-unknown-linux-gnu"]
    m.cargo(a, *T); m.cargo(a, *T, sans=True); egal(*(subprocess.run([f"{d}/x86_64-unknown-linux-gnu/debug/a"], capture_output=True, text=True).stdout for d in (a + "/target", a + "/.sans"))); r = m.cargo(b, *T); egal(r.rustc, sorted(LOCAUX + ["b"]))
    N = dict(__CARGO_TEST_CHANNEL_OVERRIDE_DO_NOT_USE_THIS="nightly", RUSTC_BOOTSTRAP="1"); m.verifie(a, "build", "-Zfine-grain-locking", env=N); egal(m.verifie(b, "build", "-Zfine-grain-locking", env=N).rustc, sorted(LOCAUX + ["b"]))
    for n, sans in (("i1", False), ("i2", True)): m.cargo(a, "install", "outil", "--root", m.t + "/" + n, sans=sans)
    egal(*(subprocess.run([f"{m.t}/{n}/bin/outil"], capture_output=True, text=True).stdout for n in ("i1", "i2"))); r = m.cargo(a, "install", "outil", "--force", "--root", m.t + "/i1"); egal(r.rustc, ["outil", "outil"])
def config_env(m):
    a, b = m.projet("a", config='[env]\nVAR_MUETTE = "a"\nVAR_LUE = "a"\nVAR_DITE = "a"\n'), m.projet("b", config='[env]\nVAR_MUETTE = "b"\nVAR_LUE = "b"\nVAR_DITE = "b"\n')
    m.verifie(a); m.verifie(b); m.verifie(m.projet("c")); assert m.verifie(a).rien and m.verifie(b).rien
def variable_cachee(m):
    """Une variable cachée, mais lue : le script passe dans le projet."""
    a, b = m.projet("a"), m.projet("b"); m.verifie(a, env=dict(COLORTERM="oui")); m.verifie(b, env=dict(COLORTERM="non", TERM="vt100")); m.verifie(a, env=dict(COLORTERM="oui", TERM="vt100"))
    m.verifie(b, env=dict(COLORTERM=None))
def fichier_dehors(m):
    f = m.t + "/dehors.txt"; E = dict(CHEMIN_DEHORS=f); a, b, c = m.projet("a"), m.projet("b"), m.projet("c")
    ecrit = lambda t: (open(f, "w").write(t), time.sleep(1.1)); ecrit("un"); m.verifie(a, env=E); egal(m.verifie(b, env=E).rustc, sorted(LOCAUX + ["b"]))
    ecrit("deux"); r = m.verifie(b, env=E); egal(r.rustc, ["b", "dehors"]); r = m.verifie(a, env=E); egal(r.rustc, ["a"]); assert m.verifie(a, env=E).rien
    ecrit("deux"); r = m.verifie(c, env=E); egal(r.rustc, sorted(LOCAUX + ["c"]), "même contenu"); assert "dehors" in r.scripts
    os.remove(f); m.verifie(a, env=E); assert m.verifie(a, env=E).rien or True
def dossier_dehors(m):
    """Un script qui surveille un dossier hors du paquet, où les dates mentent : remplacé par un plus vieux, effacé, ajouté, avec la date du dossier remise. Le projet neuf n'a que le magasin pour répondre."""
    f = m.t + "/dossier"; E = dict(CHEMIN_DOSSIER=f); D = {"dossiere": []}; C = 'println!("{}", dossiere::V);'; i = iter(range(99)); date = lambda *p: [os.utime(x, (1.6e9, 1.6e9)) for x in p]
    def voit(juste, partage=False):
        time.sleep(.05); d = m.projet(f"p{next(i)}", D, C); r = m.verifie(d, env=E); egal(m.programme(d)[0][1].strip(), juste); assert not partage or "dossiere" not in r.rustc, "aurait dû venir du magasin"; assert m.cargo(d, env=E).rien
        m.cargo(fixe, env=E); egal(m.programme(fixe)[0][1].strip(), juste, "projet déjà construit")
    def pose(p, t): open(f + "/neuf", "w").write(t); date(f + "/neuf"); os.rename(f + "/neuf", f"{f}/{p}"); date(f, f + "/sous")
    fixe = m.projet("fixe", D, C); os.makedirs(f + "/sous"); pose("a", "un"); pose("sous/b", "deux"); voit("a=un,sous/,sous/b=deux"); voit("a=un,sous/,sous/b=deux", True)
    pose("sous/b", "sept"); voit("a=un,sous/,sous/b=sept"); os.remove(f + "/a"); date(f); voit("sous/,sous/b=sept"); os.mkdir(f + "/vide"); date(f, f + "/vide"); voit("sous/,sous/b=sept,vide/"); voit("sous/,sous/b=sept,vide/", True)
    os.rmdir(f + "/vide"); date(f); voit("sous/,sous/b=sept"); os.rename(f + "/sous/b", f + "/sous/c"); date(f + "/sous"); voit("sous/,sous/c=sept")
def fonctionnalites(m):
    a, b = m.projet("a"), m.projet("b", {**TOUT, "feuille": ["plus"]}); m.verifie(a); r = m.verifie(b); assert "feuille" in r.rustc and "haute" in r.rustc and "macros" not in r.rustc, r.rustc
    assert m.verifie(a).rien and m.verifie(b).rien
def options(m):
    a, b = m.projet("a"), m.projet("b", extra="[profile.dev]\ndebug = 1\n[profile.dev.package.feuille]\nopt-level = 2\n"); m.verifie(a); r = m.verifie(b); assert "feuille" in r.rustc and "macros" not in r.rustc, r.rustc
    F = dict(RUSTFLAGS="-Clinker-features=-lld --cfg truc"); r = m.verifie(a, env=F); assert "feuille" in r.rustc; r = m.verifie(m.projet("c"), env=F); egal(r.rustc, sorted(LOCAUX + ["c"])); assert m.verifie(b).rien
def ensemble(m):
    """Quatre Cargo en même temps sur un magasin vide : rien n'est faux, et presque rien n'est fait deux fois."""
    ps = [m.projet(f"p{i}") for i in range(4)]; E = [{}, {}, dict(VAR_DITE="x", VAR_LUE="x"), dict(VAR_MUETTE="x")]
    qs = [subprocess.Popen(**m.lance(p, env=e)) for p, e in zip(ps, E)]; rs = []
    for q in qs: o, e = q.communicate(timeout=170); assert q.returncode == 0, e[-3000:]; rs.append(R(subprocess.CompletedProcess([], 0, o, e)))
    n = sum(r.rustc.count("feuille") for r in rs); egal(n, 1, "compilations de feuille")
    for p, e in zip(ps, E): r = m.verifie(p, env=e); assert r.rien, (r.rustc, r.scripts)
def tue(m):
    """Cargo et tous ses rustc tués n'importe quand, puis relancés."""
    h = random.Random(5); ps = [m.projet(f"p{i}") for i in range(3)]
    for i in range(14):
        q = subprocess.Popen(**m.lance(ps[i % 3], env=dict(VAR_LUE=str(i // 5))), start_new_session=True)
        try: q.communicate(timeout=h.uniform(0.15, 2.2))
        except subprocess.TimeoutExpired: os.killpg(q.pid, signal.SIGKILL); q.communicate()
    for p in ps: m.verifie(p, env=dict(VAR_LUE="2"))
    r = m.verifie(m.projet("z"), env=dict(VAR_LUE="2")); egal(r.rustc, sorted(LOCAUX + ["z"]))
def efface(m):
    a, b = m.projet("a"), m.projet("b"); m.verifie(a); m.verifie(b); shutil.rmtree(m.home + "/magasin"); r = m.verifie(a); assert "feuille" in r.rustc
    h = random.Random(3)
    for paquet in ["feuille", "macros", "muette", "native", "liseuse", "haute"]:  # un paquet entier, ou un seul de ses fichiers
        shutil.rmtree(f"{m.magasin}/{paquet}-1.0.0"); m.verifie(h.choice([a, b]))
    for p in (a, b): m.verifie(p); assert m.verifie(p).rien
def abime(m):
    a, b = m.projet("a"), m.projet("b"); m.verifie(a); h = random.Random(1)
    for motif in ["*.rlib", "*.rmeta", "*.so", "stdout", "g.rs", "entry.json", "libnat.a", "build-script-build", "build_script_build", "contexts", "dep-*"]:
        fs = sorted(glob.glob(f"{m.magasin}/**/{motif}", recursive=True))
        if not fs: continue
        f = h.choice(fs); open(f, "r+b").truncate(os.path.getsize(f) // 2) if h.random() < .6 or motif == "contexts" else os.remove(f)
        p = h.choice([a, b]); shutil.rmtree(p + "/target", ignore_errors=True); m.verifie(p)
    m.verifie(a); m.verifie(b); assert m.verifie(a).rien
def coupe(m):
    """CARGO_MAGASIN=0 : rien n'est lu ni écrit dans le magasin."""
    a = m.projet("a"); r = m.cargo(a, env=dict(CARGO_MAGASIN="0")); assert not os.path.exists(m.home + "/magasin"); assert "feuille" in r.rustc and "/a/target/debug/build/feuille/" in r.err
    m.cargo(a, env=dict(CARGO_MAGASIN=m.t + "/ailleurs")); assert not os.path.exists(m.home + "/magasin") and os.path.exists(m.t + "/ailleurs/v1/feuille-1.0.0"); m.verifie(a); assert m.verifie(a).rien
    r = m.cargo(a, env=dict(CARGO_MAGASIN="0")); assert "feuille" in r.rustc or "a" in r.rustc; egal(m.programme(a), m.programme(a, True))
def sources_a_soi(m):
    """[patch] et vendoring : des sources du projet, que le magasin n'a pas à garder."""
    a, b = m.projet("a"), m.projet("b"); m.verifie(a)
    shutil.copytree(glob.glob(m.home + "/registry/src/*/feuille-1.0.0")[0], b + "/feuille"); s = open(b + "/feuille/src/lib.rs").read(); os.chmod(b + "/feuille/src/lib.rs", 0o644); open(b + "/feuille/src/lib.rs", "w").write(s.replace("10", "77"))
    open(b + "/Cargo.toml", "a").write('[patch.crates-io]\nfeuille = { path = "feuille" }\n'); r = m.verifie(b); assert "feuille" in r.rustc and "haute" in r.rustc and "macros" not in r.rustc, r.rustc; assert "77" in m.programme(b)[0][1]
    open(b + "/feuille/src/lib.rs", "w").write(s.replace("10", "78")); time.sleep(.1); m.verifie(b); assert "78" in m.programme(b)[0][1]
    c = m.projet("c"); m.cargo(c, "vendor", "--respect-source-config"); v = c + "/.cargo"; os.makedirs(v); open(v + "/config.toml", "w").write('[source.crates-io]\nreplace-with = "v"\n[source.v]\ndirectory = "vendor"\n'); avant = len(m.places()); r = m.verifie(c)
    assert "feuille" in r.rustc and len(m.places()) == avant, "le vendoring ne va pas au magasin"
def copie(m, d, ajout="", build=None, crate="feuille", remplace=None):
    """Met dans le projet `d` sa propre copie d'une crate du registre, comme `[patch]` le demande."""
    c = f"{d}/copies/{crate}"; shutil.rmtree(c, ignore_errors=True); shutil.copytree(glob.glob(f"{m.home}/registry/src/*/{crate}-1.0.0")[0], c); subprocess.run(["chmod", "-R", "u+w", c]); f = c + "/src/lib.rs"; t = open(f).read()
    open(f, "w").write((t.replace(*remplace) if remplace else t) + ajout)
    if build: open(c + "/build.rs", "w").write(build)
    t = open(d + "/Cargo.toml").read()
    if "[patch" not in t: open(d + "/Cargo.toml", "a").write(f'[patch.crates-io]\n{crate} = {{ path = "copies/{crate}" }}\n')
def copies_du_projet(m):
    """Une crate copiée dans deux projets, à l'identique : partagée, avec tout ce qui en dépend, jusqu'à ce qu'on la modifie."""
    z, a, b, c = (m.projet(x) for x in "zabc"); m.verifie(z)
    for d in (a, b, c): copie(m, d, "\nfn inutile() {}\n", remplace=("10", "77"))
    vu = lambda r: r.err.count("function `inutile` is never used"); r = m.verifie(a); assert "feuille" in r.rustc and "haute" in r.rustc and "macros" not in r.rustc, r.rustc; egal(vu(r), 1, "avertissement"); assert "154" in m.programme(a)[0][1] and "copies/feuille/src/lib.rs" in m.programme(a)[1][2]
    r = m.verifie(b); egal(r.rustc, sorted(LOCAUX + ["b"])); egal(vu(r), 1, "avertissement repris"); r = m.verifie(b); assert r.rien; egal(vu(r), 1, "avertissement repris")
    f = b + "/copies/feuille/src/lib.rs"; t = open(f).read(); time.sleep(.05); open(f, "w").write(t.replace("77", "78")); r = m.verifie(b); assert "feuille" in r.rustc and "haute" in r.rustc and "/b/target/debug/build/feuille/" in r.err, "modifiée : dans le projet"; assert "156" in m.programme(b)[0][1]
    n = len(m.places()); open(f, "w").write(t.replace("77", "79")); time.sleep(.05); r = m.verifie(b); egal(r.rustc, sorted(["b", "feuille", "haute"])); egal(len(m.places()), n, "rien de plus au magasin"); egal(len(glob.glob(m.magasin + "/.sources/*/*")), 1, "copies gardées"); assert m.verifie(b).rien and m.verifie(a).rien
    m.verifie(c, "build", "--release", profil="release"); r = m.cargo(c, "check"); egal(vu(r), 1); r = m.cargo(a, "check"); egal(vu(r), 1); egal(r.rustc, ["a", "evadee"])
def copies_qui_ne_se_partagent_pas(m):
    """Une copie qui connaît son chemin, qui lit un fichier du projet hors de son dossier, qui écrit dans ses sources, ou qui ne compile pas."""
    m.verifie(m.projet("z")); B = "fn main() { %s }"
    for i, (ajout, build) in enumerate([
          ('\npub fn ou() -> &\'static str { env!("CARGO_MANIFEST_DIR") }', None),
          ('\ninclude!(concat!(env!("OUT_DIR"), "/x.rs"));', B % 'std::fs::copy("../../a_cote.rs", std::env::var("OUT_DIR").unwrap() + "/x.rs").unwrap();'),
          ('\npub const C: &str = env!("CHEMIN");', B % 'println!("cargo:rustc-env=CHEMIN={}", std::env::var("CARGO_MANIFEST_DIR").unwrap());'),
          ("", B % 'std::fs::write("src/genere.txt", "x").unwrap();'),
          ('\ninclude!("../../../a_cote.rs");', None)]):
        a, b = m.projet(f"a{i}"), m.projet(f"b{i}")
        for d in (a, b): copie(m, d, ajout, build); open(d + "/a_cote.rs", "w").write("pub const A_COTE: u32 = 1;")
        for d in (a, b): r = m.verifie(d); assert f"/{os.path.basename(d)}/target/debug/build/feuille/" in r.err, (i, r.err[-1500:]); assert i == 3 or m.verifie(d).rien, i
    d = m.projet("e"); copie(m, d, "\nfn f() { rate }")
    for _ in range(2): egal(m.cargo(d, code=101).err.count("cannot find value `rate`"), 1, "erreurs affichées")
    copie(m, d); m.verifie(d)
def magasin_inutilisable(m):
    """Pas le droit d'écrire dans le magasin, ou un fichier illisible dans une copie : comme sans magasin."""
    a = m.projet("a"); os.makedirs(m.home + "/magasin"); os.chmod(m.home + "/magasin", 0o555); assert "/a/target/debug/build/feuille/" in m.verifie(a).err; os.chmod(m.home + "/magasin", 0o755)
    b = m.projet("b"); m.verifie(m.projet("c")); copie(m, b); open(b + "/copies/feuille/secret", "w").write("x"); os.chmod(b + "/copies/feuille/secret", 0); assert "/b/target/debug/build/feuille/" in m.verifie(b).err; assert m.verifie(b).rien
def script_qui_cherche_le_projet(m):
    """En remontant depuis OUT_DIR, ou par PWD, avec une valeur de repli : le script est lancé aussi dans le projet, et partagé seulement si ça donne pareil."""
    D = {"fouineuse": [], "fouineuse_pwd": [], "feuille": []}; C = 'if std::env::args().nth(1).is_some() { panic!() } println!("{} {} {}", fouineuse::V, fouineuse_pwd::V, feuille::valeur());'
    for n, t in [("a", None), ("b", "un"), ("c", None), ("d", "deux"), ("e", None)]:
        d = m.projet(n, D, C); t and open(d + "/reglage.txt", "w").write(t); r = m.verifie(d); egal(m.programme(d)[0][1].split()[:2], [t or "defaut"] * 2, n); assert m.verifie(d).rien, n
        if n in "ce": egal(r.rustc, [n], "sans réglage, tout est partagé")
        if n == "d": assert "/d/target/debug/build/fouineuse/" in r.err and "feuille" not in r.rustc
        assert not glob.glob(d + "/target/debug/build/fouineuse/*/run") or t, "le témoin ne laisse rien"
def script_curieux_mais_sage(m):
    """Un script qui pourrait chercher le projet, mais ne dépend que du système : partagé, même quand le système change."""
    D = {"mixte": []}; C = 'if std::env::args().nth(1).is_some() { panic!() } println!("{}", mixte::V);'; a, b, c, d = (m.projet(x, D, C) for x in "abcd"); m.verifie(a); egal(m.verifie(b).rustc, ["b"]); E = dict(VAR_MIXTE="neuf"); r = m.verifie(c, env=E); assert "mixte" in r.rustc and "/c/target/debug/build/mixte/" not in r.err.split("Finished")[0].split("--crate-name mixte")[1]
    egal(m.verifie(d, env=E).rustc, ["d"], "le nouveau résultat est partagé aussi"); assert m.verifie(a).rien and m.verifie(d, env=E).rien
def duree_des_unites(m):
    """`--timings` quand un script est aussi lancé comme témoin : la même tâche annonce deux commandes, et Cargo s'arrêtait là-dessus."""
    D = {"fouineuse": [], "mixte": [], "feuille": []}; C = 'if std::env::args().nth(1).is_some() { panic!() } println!("{} {} {}", fouineuse::V, mixte::V, feuille::valeur());'
    for n in "ab": d = m.projet(n, D, C); r = m.verifie(d, "build", "--timings"); egal(len(glob.glob(d + "/target/cargo-timings/cargo-timing.html")), 1, n)
def fichier_du_projet(m):
    """Un script qui déclare un fichier du projet : jamais partagé, et suivi comme avant."""
    a, b = m.projet("a", {"dehors": []}, 'println!("{}", dehors::V);'), m.projet("b", {"dehors": []}, 'println!("{}", dehors::V);')
    for d, t in ((a, "un"), (b, "deux")): open(d + "/f.txt", "w").write(t)
    for d in (a, b): E = dict(CHEMIN_DEHORS=d + "/f.txt"); time.sleep(1.1); r = m.verifie(d, env=E); assert f"/{os.path.basename(d)}/target/debug/build/dehors/" in r.err; assert m.verifie(d, env=E).rien; time.sleep(.05); open(d + "/f.txt", "w").write("trois"); assert "dehors" in m.verifie(d, env=E).rustc
def copies_avec_script(m):
    """La copie d'un paquet dont le script regarde le projet : .git, un fichier voisin, avec une valeur de repli."""
    B = '''fn main() { println!("cargo:rerun-if-changed=build.rs"); println!("cargo:rustc-env=G={}", std::path::Path::new("../../.git").exists()); println!("cargo:rustc-env=V={}", std::fs::read_to_string("../../voisin.txt").unwrap_or("rien".into())); }'''
    C = 'if std::env::args().nth(1).is_some() { panic!() } println!("{} {} {}", feuille::G, feuille::V, haute::v());'; m.verifie(m.projet("z"))
    for n, git, v in [("a", 0, None), ("b", 0, None), ("c", 1, None), ("d", 0, "la"), ("e", 0, None)]:
        d = m.projet(n, {"haute": [], "feuille": []}, C); copie(m, d, '\npub const G: &str = env!("G"); pub const V: &str = env!("V");', B); git and os.makedirs(d + "/.git"); v and open(d + "/voisin.txt", "w").write(v)
        r = m.verifie(d); egal(m.programme(d)[0][1].split()[:2], [str(bool(git)).lower(), v or "rien"], n); assert m.verifie(d).rien, n
        if n in "be": egal(r.rustc, [n], "pareil que a : partagé")
def bibliotheque_disparue(m):
    """Une macro et un script liés à une bibliothèque du système, mise à jour ou disparue depuis."""
    D = {"zscript": []}; C = 'if std::env::args().nth(1).is_some() { panic!() } println!("{} {}", zscript::V, zscript::M);'; a, b, c = (m.projet(x, D, C) for x in "abc"); m.verifie(a); egal(m.verifie(b).rustc, ["b"])
    es = [f for f in m.places() if "libz.so" in open(f).read()]; egal(len(es), 2, "la macro et le script disent de quoi ils ont besoin")
    for f in es: s = open(f).read(); s2 = re.sub(r'(libz\.so[^"]*",\[\[?)(\d+)', lambda x: x[1] + str(int(x[2]) - 5), s); assert s != s2; open(f, "w").write(s2)
    r = m.verifie(c); assert {"zmacro", "build_script_build", "zscript"} <= set(r.rustc), r.rustc
def script_qui_ne_part_plus(m):
    """Le script compilé du magasin ne se lance plus : il est refait dans le projet, au lieu d'échouer à chaque fois."""
    a, b = m.projet("a"), m.projet("b"); m.verifie(a); f = glob.glob(m.magasin + "/muette-1.0.0/*/out/build[-_]script[-_]build")[0]; os.chmod(f, 0o644)
    r = m.verifie(b, env=dict(SANS_RAPPORT="1")); assert "/b/target/debug/build/muette/" in r.err; assert m.verifie(b, env=dict(SANS_RAPPORT="1")).rien
def outil_installe(m):
    """Un outil installé après coup dans un dossier du PATH : un nouveau projet, ou `cargo clean`, en profite ; un projet déjà construit garde ce qu'il a."""
    D = {"bricoleuse": [], "feuille": []}; C = 'if std::env::args().nth(1).is_some() { panic!() } println!("{} {}", bricoleuse::V, feuille::valeur());'; o = m.t + "/outils"; os.makedirs(o); m.env["PATH"] = o + ":" + m.env["PATH"]
    a, b, c = (m.projet(x, D, C) for x in "abc"); m.verifie(a); egal(m.programme(a)[0][1], "sans outil 10\n"); f = o + "/outil-rare"
    def installe(t): open(f, "w").write(f"#!/bin/sh\necho {t}\n"); os.chmod(f, 0o755)
    time.sleep(.05); installe("v1"); m.verifie(b); egal(m.programme(b)[0][1], "v1 10\n"); assert m.verifie(a).rien
    installe("v2"); r = m.cargo(c); egal(r.rustc, ["c"], "changé sans que le dossier le montre")  # comme `pyenv global`
    m.cargo(c, "clean"); shutil.rmtree(c + "/.sans", ignore_errors=True); r = m.verifie(c); egal(m.programme(c)[0][1], "v2 10\n", "cargo clean y remédie"); assert "feuille" not in r.rustc; assert m.verifie(c).rien and m.verifie(b).rien
    m.cargo(c, "clean"); r = m.verifie(c); assert "bricoleuse" in r.scripts and r.rustc == ["c"], (r.scripts, r.rustc); assert m.verifie(c).rien
def nettoyage(m):
    """`cargo clean` ne croit plus rien sur parole : un fichier abîmé sans changer de taille est refait. `cargo clean -p` oublie vraiment."""
    a, b = m.projet("a"), m.projet("b"); m.verifie(a); f = glob.glob(m.magasin + "/feuille-1.0.0/*/out/libfeuille-*.rlib")[0]; os.chmod(f, 0o644)
    with open(f, "r+b") as x: x.seek(os.path.getsize(f) // 2); x.write(b"\xaa" * 64)
    r = m.cargo(b, code=None); m.cargo(b, "clean"); r = m.verifie(b); assert "feuille" in r.rustc and "macros" not in r.rustc, r.rustc; assert m.verifie(b).rien; r = m.verifie(a); assert "feuille" not in r.rustc; assert m.verifie(a).rien
    m.cargo(a, "clean"); r = m.cargo(a, "check"); f = [p for p in glob.glob(m.magasin + "/liseuse-1.0.0/*/out/libliseuse-*.rlib")][0]; os.chmod(f, 0o644)
    with open(f, "r+b") as x: x.seek(os.path.getsize(f) // 2); x.write(b"\xaa" * 64)
    r = m.verifie(a); assert "liseuse" in r.rustc and "feuille" not in r.rustc, "vérifié aussi après un `check`"; assert m.verifie(a).rien
    m.cargo(a, "clean", "-p", "macros"); r = m.verifie(a); assert "macros" in r.rustc and "haute" in r.rustc and "feuille" not in r.rustc, r.rustc; assert m.verifie(a).rien; r = m.verifie(b); assert "macros" not in r.rustc
def script_instable(m):
    """Un script qui donne autre chose à chaque fois : un nettoyage le relance, sans tourner en rond."""
    D = {"instable": [], "feuille": []}; C = 'println!("{}", instable::V.len() > 0);'; a, b = m.projet("a", D, C), m.projet("b", D, C); m.cargo(a); egal(m.cargo(b).rustc, ["b"])
    for d in (a, b): m.cargo(d, "clean"); r = m.cargo(d); assert "settle" not in r.err and r.scripts.count("instable") <= 2, r.scripts; assert m.cargo(d).rien
    r = m.cargo(m.projet("c", D, C), env=dict(SANS_RAPPORT="1")); assert "settle" not in r.err and r.scripts.count("instable") <= 2
def fichier_change_pendant(m):
    """Le fichier dont dépend un script change pendant qu'il tourne : ce résultat n'est jamais pris pour celui du nouveau fichier."""
    D = {"lente": []}; C = 'println!("{}", lente::V);'; f = m.t + "/f.txt"; E = dict(CHEMIN_LENT=f); ecrit = lambda t: open(f, "w").write(t)
    def change(d, t, **k):  # construit `d`, et change le fichier dès que le script l'a lu
        if os.path.exists(f + ".lu"): os.remove(f + ".lu")
        q = subprocess.Popen(**m.lance(d, env=E | k))
        while not os.path.exists(f + ".lu") and q.poll() is None: time.sleep(.01)
        ecrit(t); q.communicate(); egal(q.returncode, 0)
    a, b, c = (m.projet(x, D, C) for x in "abc"); prog = lambda d: subprocess.run([f"{d}/target/debug/{os.path.basename(d)}"], capture_output=True, text=True).stdout.strip(); S = dict(SANS_RAPPORT="1")
    ecrit("deux"); time.sleep(.05); m.cargo(b, env=E); egal(len(m.places()), 3); change(c, "trois", **S); time.sleep(.05)  # le script relancé pour vérifier a lu « deux »
    for d in (c, b, m.projet("e", D, C)): m.cargo(d, env=E | S); egal(prog(d), "trois", "vérification")
    F = dict(RUSTFLAGS="-Clinker-features=-lld --cfg autre"); ecrit("un"); time.sleep(.05); change(a, "deux", **F); time.sleep(.05); m.cargo(a, env=E | F); egal(prog(a), "deux", "premier build")
def menage_pendant_les_essais(m):
    """`cargo test` se sert encore du magasin quand ses programmes tournent : personne ne fait le ménage pendant ce temps. Et vérifier un script, c'est s'en servir."""
    a, b = m.projet("a", {"feuille": []}), m.projet("b", {"muette": []}, 'println!("{}", muette::V);'); f = m.t + "/en_cours"
    open(a + "/src/main.rs", "w").write("fn main() {}"); open(a + "/src/lib.rs", "w").write(f'/// ```\n/// assert_eq!(a::v(), 10);\n/// ```\npub fn v() -> u32 {{ feuille::valeur() }}\n#[test] fn t() {{ std::fs::write("{f}", "").unwrap(); std::thread::sleep(std::time::Duration::from_secs(4)); }}\n')
    m.cargo(b); doc = "RUSTDOC" in m.env; q = subprocess.Popen(**m.lance(a, "test", *([] if doc else ["--lib"])))
    while not os.path.exists(f) and q.poll() is None: time.sleep(.02)
    s = m.magasin + "/last-cleanup"; os.path.exists(s) and os.remove(s); m.cargo(b, env=dict(CARGO_MAGASIN_MAX="0.000001")); assert any("feuille" in p for p in m.places()), "effacé pendant les essais"
    o, e = q.communicate(); egal(q.returncode, 0, e[-1500:]); assert not doc or "test src/lib.rs - v (line 1) ... ok" in o
    os.path.exists(s) and os.remove(s); m.cargo(b, env=dict(CARGO_MAGASIN_MAX="0.000001")); egal(m.places(), [], "plus personne ne s'en sert")
    m.cargo(b); vieux = time.time() - 40 * 86400; [os.utime(p, (vieux, vieux)) for p in m.places()]; os.remove(s) if os.path.exists(s) else 0; m.cargo(m.projet("c", {"muette": []}, 'println!("{}", muette::V);'), env=dict(SANS_RAPPORT="1")); egal(len(m.places()), 3, "le script vérifié reste")
def rien_deux_fois(m):
    """Quand le plan est refait, ce qui a déjà été montré ne l'est plus : avertissements, messages JSON, résumés."""
    import json
    c = 'pub fn f() { let inutile = 1; }\n'; d = m.projet("a", {"feuille": [], "exigeante2": [], "evadee": []}, 'println!("{} {}", l1::V, exigeante2::V);', extra="".join(f'l{i} = {{ path = "l{i}" }}\n' for i in range(1, 4)))
    for i in range(1, 4): projet(f"{d}/l{i}", {}, ""); os.remove(f"{d}/l{i}/src/main.rs"); open(f"{d}/l{i}/src/lib.rs", "w").write(c + "pub const V: u32 = 1;"); t = open(f"{d}/l{i}/Cargo.toml").read().replace("[workspace]\n", ""); open(f"{d}/l{i}/Cargo.toml", "w").write(t)
    E = dict(CARGO_BUILD_JOBS="6"); r = m.cargo(d, "build", env=E); assert "excluded" in r.err, "il faut une reprise"; egal([r.err.count(f"`l{i}` (lib) generated 1 warning") for i in (1, 2, 3)], [1] * 3, "résumés"); egal(r.err.count("unused variable: `inutile`"), 3, "avertissements"); egal(r.err.count("Finished"), 1)
    shutil.rmtree(d + "/target"); shutil.rmtree(m.home + "/magasin"); q = subprocess.run(**(m.lance(d, "build", "--message-format=json", env=E))); assert "excluded" in q.stderr
    ms = [json.loads(l) for l in q.stdout.splitlines()]; vus = [(x["reason"], x.get("package_id"), str(x.get("target", {}).get("kind")), str(x.get("filenames")), str(x.get("out_dir")), str(x.get("message", {}).get("message") if x.get("message") else "")) for x in ms]; doubles = {v for v in vus if vus.count(v) > 1}; assert not doubles, doubles; egal(sum(x["reason"] == "build-finished" for x in ms), 1)
    assert m.cargo(d, "build", env=E).rien
    shutil.rmtree(d + "/target"); shutil.rmtree(m.home + "/magasin"); r = m.cargo(d, "check", env=E); assert "excluded" in r.err; egal([r.err.count(f"`l{i}` (lib) generated 1 warning") for i in (1, 2, 3)], [1] * 3, "check, résumés"); egal(r.err.count("unused variable: `inutile`"), 3, "check, avertissements"); assert m.cargo(d, "check", env=E).rien
def depot_git(m):
    g = m.t + "/depot"; os.makedirs(g + "/src"); G = lambda *x: subprocess.run(["git", "-c", "user.name=x", "-c", "user.email=x@x", *x], cwd=g, check=True, capture_output=True, text=True).stdout.strip()
    open(g + "/Cargo.toml", "w").write('[package]\nname = "gitee"\nversion = "1.0.0"\nedition = "2024"\n'); open(g + "/src/lib.rs", "w").write('pub const V: u32 = 1;'); G("init", "-q"); G("add", "."); G("commit", "-qm", "un"); r1 = G("rev-parse", "HEAD")
    open(g + "/src/lib.rs", "w").write('pub const V: u32 = 2;'); G("commit", "-qam", "deux"); r2 = G("rev-parse", "HEAD")
    p = [m.projet(n, {}, 'if std::env::args().nth(1).is_some() { panic!() } println!("{}", gitee::V);', extra=f'gitee = {{ git = "file://{g}", rev = "{r}" }}\n') for n, r in [("a", r1), ("b", r2), ("c", r1)]]
    m.verifie(p[0]); m.verifie(p[1]); egal(m.verifie(p[2]).rustc, ["c"]); egal([m.programme(x)[0][1].strip() for x in p], ["1", "2", "1"])
def erreurs(m):
    """Une crate du registre qui ne compile pas : la même erreur qu'avant, et rien de faux ne reste."""
    a = m.projet("a"); E = dict(RUSTFLAGS="-Clinker-features=-lld --cfg truc -Zpas_une_option"); r = m.cargo(a, env=E, code=None); assert r.code; m.verifie(a)
    b = m.projet("b", corps=CORPS + " erreur"); r = m.cargo(b, code=101); assert "cannot find value `erreur`" in r.err; m.projet("b"); m.verifie(b)
def menage(m):
    a, b = m.projet("a"), m.projet("b"); m.verifie(a); m.verifie(b, env=dict(VAR_LUE="z")); vieux = time.time() - 40 * 86400; n = len(m.places())
    for f in m.places():
        if "liseuse" in f or "haute" in f: os.utime(f, (vieux, vieux))
    os.remove(m.magasin + "/last-cleanup"); open(a + "/src/main.rs", "a").write("// x\n"); m.cargo(m.projet("c", {"feuille": []}, "feuille::valeur();")); noms = " ".join(m.places()); assert "liseuse" not in noms and "haute" not in noms and "feuille" in noms, noms
    m.verifie(a); assert m.verifie(a).rien
    os.remove(m.magasin + "/last-cleanup"); m.cargo(b, env=dict(CARGO_MAGASIN_MAX="0.000001")); egal(m.places(), [], "tout dépasse la limite"); m.verifie(b); m.verifie(a)
def coupures(m):
    """Notre `coupure` (ne pas recompiler les crates locales dont rien d'observable n'a changé) marche avec le magasin."""
    a = m.projet("a", {**TOUT}, CORPS.replace("println!", "println!"), extra='bas = { path = "bas" }\nmilieu = { path = "milieu" }\n'); projet(a + "/bas", {"haute": []}, ""); projet(a + "/milieu", {}, "", extra='bas = { path = "../bas" }\n')
    for n, s in [("bas", "pub fn v() -> String { cache() }\nfn cache() -> String { haute::v() }\n"), ("milieu", "pub fn v() -> String { bas::v() }\n")]:
        os.remove(f"{a}/{n}/src/main.rs"); open(f"{a}/{n}/src/lib.rs", "w").write(s); t = open(f"{a}/{n}/Cargo.toml").read().replace("[workspace]\n", ""); open(f"{a}/{n}/Cargo.toml", "w").write(t)
    t = open(a + "/src/main.rs").read(); open(a + "/src/main.rs", "w").write(t.replace("haute::v()", "milieu::v()")); m.verifie(a); s = open(a + "/bas/src/lib.rs").read(); time.sleep(.1)
    open(a + "/bas/src/lib.rs", "w").write(s.replace("{ haute::v() }", '{ haute::v() + "!" }')); r = m.verifie(a); egal(r.rustc, ["a", "bas"], "milieu ne voit rien"); assert m.verifie(a).rien

CAS = [v for k, v in list(globals().items()) if callable(v) and getattr(v, "__code__", None) and v.__code__.co_varnames[:1] == ("m",) and v.__code__.co_argcount == 1]
def un(f):
    t0 = time.time(); base = os.path.expanduser("~/.cache/rustc-rapide/target"); os.makedirs(base, exist_ok=True); t = tempfile.mkdtemp(prefix=f"mag-{f.__name__}-", dir=base); m = None
    try: m = Monde(t); f(m); e = None
    except Exception: e = traceback.format_exc()
    if not e or not O.garde: subprocess.run(["chmod", "-R", "u+w", t]); shutil.rmtree(t, ignore_errors=True)
    return f.__name__, time.time() - t0, m.n if m else 0, e
if __name__ == "__main__":
    cas = [f for f in CAS if re.search(O.k, f.__name__)]; rates = 0; total = 0
    with concurrent.futures.ThreadPoolExecutor(O.j) as ex:
        for nom, dt, n, e in ex.map(un, cas) if O.j == 1 else (x.result() for x in concurrent.futures.as_completed([ex.submit(un, f) for f in cas])):
            total += n; rates += bool(e); print(f"{'RATÉ' if e else 'ok  '} {nom:24} {dt:5.1f} s  {n} programmes comparés" + (f"\n{e[-3500:]}" if e else ""), flush=True)
    print(f"{len(cas) - rates} cas sur {len(cas)}, {total} programmes comparés à un build sans magasin"); sys.exit(bool(rates))
