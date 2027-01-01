#!/usr/bin/env python3
"""semis.py <chaîne> [-j N] [-k filtre] [--ou dossier] [--garde] [--magasin] : le premier build d'un worktree neuf, semé par son voisin, doit donner
la même chose qu'un build à froid fait au même endroit avec CARGO_SEMIS=0.

Pour chaque cas : un dépôt git, le worktree principal compilé (build, check, test), une situation, puis un worktree neuf où l'on compare
  1. les sorties, les paniques et les piles de chaque programme, lancé de la racine et d'un autre dossier ; les messages du compilateur ;
     le résultat de `cargo test` et de `cargo check` ;
  2. qu'un build de plus ne refait rien, et que rien dans le nouveau `target` ne cite le voisin ;
  3. la même chose après une modification dans le nouveau, puis sans le voisin ;
  4. que le voisin n'a pas changé d'un octet ni d'une date, et que ses programmes marchent toujours."""
import argparse, concurrent.futures, fcntl, glob, hashlib, json, os, re, shutil, signal, subprocess, sys, tempfile, time
ICI = os.path.dirname(os.path.abspath(__file__)); R = os.path.dirname(os.path.dirname(ICI))
a = argparse.ArgumentParser(); a.add_argument("chaine"); a.add_argument("-j", type=int, default=3); a.add_argument("-k", default="")
a.add_argument("--ou", default=R + "/target"); a.add_argument("--garde", action="store_true"); a.add_argument("--fils", default="3"); a.add_argument("--magasin", action="store_true", help="avec des crates d'un registre et un paquet rustiné, dans un magasin propre à chaque cas ; le build de référence n'a ni semis ni magasin")
o = a.parse_args(); T = f"{R}/tc/{o.chaine}/bin"
ENV = {k: v for k, v in os.environ.items() if not k.startswith(("CARGO", "RUST", "GIT"))}
VIDE = R + "/target/cargo-home-vide"; os.makedirs(VIDE, exist_ok=True)  # sans le rustc-wrapper de la machine : un wrapper vide coupe le cache d'informations de Cargo, dont le semis se sert
ENV.update(CARGO_HOME=VIDE, CARGO_TARGET_X86_64_UNKNOWN_LINUX_GNU_LINKER=os.path.expanduser("~/.cargo/cc-rapide"), RUSTC=f"{T}/rustc", CARGO_NET_OFFLINE="true", CARGO_TERM_COLOR="never", CARGO_BUILD_JOBS=o.fils, LC_ALL="C", TERM="xterm",
           RUSTFLAGS="-Clinker-features=-lld", GIT_AUTHOR_NAME="x", GIT_AUTHOR_EMAIL="x@x", GIT_COMMITTER_NAME="x", GIT_COMMITTER_EMAIL="x@x")

SANS = {"CARGO_SEMIS": "0", "CARGO_MAGASIN": "0"}
# Les programmes corrigés au lieu d'être reliés : rustc les compare à ceux de l'éditeur de liens, et on compte
JOURNAL = tempfile.mktemp(prefix="raccord-semis-", dir=o.ou); ENV.update(RUSTC_RACCORD_CHECK="1", CARGO_RACCORD_LOG=JOURNAL)
def sh(cmd, cwd, **e): return subprocess.run(cmd, cwd=cwd, env=dict(ENV, **e), capture_output=True, text=True)
class Arbre:
    """un worktree"""
    def __init__(s, d, ws="/rust", env=ENV): s.d = d; s.w = d + ws; s.env = env
    def voisin_de(s, d): return Arbre(d, s.w[len(s.d):], s.env)
    def sh(s, *cmd): return subprocess.run(cmd, cwd=s.w, env=s.env, capture_output=True, text=True)
    def ecrit(s, f, t): open(f"{s.d}/{f}", "w").write(t)
    def change(s, f, x, y):
        t = open(f"{s.d}/{f}").read(); assert x in t, (f, x); s.ecrit(f, t.replace(x, y, 1))
    def propre(s, t):
        t = re.sub(r"thread '(.*?)' \(\d+\)", r"thread '\1'", t)
        return re.sub(r"finished in [\d.]+s", "finished in _", re.sub(r"-[0-9a-f]{16}\b", "-HASH", re.sub(r"/[0-9a-f]{16}/", "/HASH/", t)))
    def cargo(s, *quoi, semis=True, tue=None, plus=None):
        env = dict(s.env, **(plus or {}), **({} if semis else SANS))
        cmd = [f"{T}/cargo", *quoi, "--message-format=json"]
        if tue is not None:
            p = subprocess.Popen(cmd, cwd=s.w, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
            try: p.wait(tue)
            except subprocess.TimeoutExpired: os.killpg(p.pid, 9); p.wait()
            return
        t = time.monotonic(); r = subprocess.run(cmd, cwd=s.w, env=env, capture_output=True, text=True)
        faites, mess = [], []
        for l in r.stdout.splitlines():
            try: m = json.loads(l)
            except ValueError: continue
            if m["reason"] == "compiler-artifact" and not m["fresh"]: faites.append(m["target"]["name"] + (" test" if m["profile"]["test"] else ""))
            if m["reason"] == "build-script-executed": pass
            if m["reason"] == "compiler-message": mess.append(s.propre(m["message"]["rendered"]))
        if "raccord: " in r.stderr + r.stdout: raise Exception("RACCORD FAUX\n" + "\n".join(re.findall(r"raccord: [^\"]{0,900}", r.stdout + r.stderr)[:1]))
        if "internal compiler error" in r.stderr + r.stdout or "panicked at" in r.stderr or "warning: the debuginfo" in r.stdout: raise Exception("ICE\n" + (r.stderr + "".join(mess))[-3000:])
        return dict(code=r.returncode, faites=sorted(faites), mess=sorted(mess), err=r.stderr, dt=time.monotonic() - t)
    def programmes(s, profil):
        """tout ce que font les programmes, lancés de deux endroits"""
        res = {}
        for p in ("prog", "petit"):
            for x in ([], ["generique"], ["ligne"], ["genere"], ["pur"], ["partage"], ["modeles"], ["ici"]) if p == "prog" else ([], ["x"]):
                for cwd in (s.w, "/"):
                    r = subprocess.run([f"{s.w}/target/{profil}/{p}", *x], cwd=cwd, capture_output=True, text=True, env={"RUST_BACKTRACE": "1"})
                    res[f"{p} {x} {cwd == '/'}"] = s.propre(f"code {r.returncode}\n{r.stdout}\n{r.stderr}")
        for i, (b, cwd) in enumerate(((f"{s.w}/bas/src/lib.rs:5", "/"), ("bas/src/lib.rs:5", s.w)) if shutil.which("gdb") else ()):
            r = subprocess.run(["gdb", "-nx", "-batch", "-ex", f"break {b}", "-ex", "run", "-ex", "info source", "-ex", "list", f"{s.w}/target/{profil}/petit"], cwd=cwd, capture_output=True, text=True, env={"DEBUGINFOD_URLS": ""})
            res[f"gdb {i}"] = "\n".join(l for l in re.sub(r"process \d+", "process _", s.propre(r.stdout)).splitlines() if re.search(r"^Located in|^\d+\s", l))  # le nom court peut commencer à la racine du dépôt, le chemin complet est le même
            if profil == "debug" and "return" not in res[f"gdb {i}"] and "x + " not in res[f"gdb {i}"]: res[f"gdb {i}"] += "\npoint d'arrêt manqué\n" + "\n".join(sorted(re.sub(r"process \d+", "process _", s.propre(r.stdout[-600:] + r.stderr[-300:])).splitlines()))  # gdb et le programme écrivent en même temps
        return res
    def essais(s, *plus, semis=True):
        r = subprocess.run([f"{T}/cargo", "test", "--no-fail-fast", *plus, "--", "--nocapture", "--test-threads=1"], cwd=s.w, env=dict(s.env, RUST_BACKTRACE="1", **({} if semis else SANS)), capture_output=True, text=True)
        return s.propre("\n".join(l for l in (r.stdout + r.stderr).splitlines() if "could not execute process `rustdoc" not in l and not re.match(r"\s*(Compiling|Finished|Fresh|Blocking)|warning: .* generated \d+ warning", l)))
    def empreinte(s):
        """chemin, contenu, date et nombre de liens de chaque fichier de target"""
        h = {}
        for d, _, fs in os.walk(s.w + "/target"):
            for f in fs:
                p = f"{d}/{f}"; st = os.lstat(p)
                if f.endswith("lock") or "/incremental/" in p and f.endswith(".lock"): continue
                h[p] = (hashlib.md5(open(p, "rb").read()).hexdigest(), st.st_mtime_ns)
        return h

def differences(x, y): return "\n".join(f"  {k}\n    semé   {a}\n    à froid {b}" for k in x if x[k] != y[k] for a, b in zip(x[k].splitlines(), y[k].splitlines()) if a != b)[:1800]
def compare(neuf, voisin, etape, profil, plus, court=False):
    """l'état semé de `neuf` contre un build à froid au même endroit"""
    pb = []; b = neuf.cargo("build", "--workspace", *plus); semees = b
    if b["code"] == 0:
        sorties = neuf.programmes(profil)
        encore = neuf.cargo("build", "--workspace", *plus)
        if encore["faites"]: pb.append(f"{etape} : un build de plus refait {encore['faites']}")
    c = neuf.cargo("check", "--workspace", *plus); e = neuf.essais(*plus) if b["code"] == 0 and not court else None
    for d, _, fs in os.walk(neuf.w + "/target") if voisin else ():
        for f in fs:
            t = open(f"{d}/{f}", "rb").read().replace(neuf.d.encode(), b""); v = voisin.d.encode()
            if "/incremental/" in d: continue  # d'anciens résultats, qui ne servent plus
            if any(not re.match(rb"[\w.-]", t[i.end():i.end()+1]) for i in re.finditer(re.escape(v), t)): pb.append(f"{etape} : {d[len(neuf.w):]}/{f} cite le voisin")
    garde = neuf.w + "/target.semis"; os.rename(neuf.w + "/target", garde)
    fb = neuf.cargo("build", "--workspace", *plus, semis=False); fc = neuf.cargo("check", "--workspace", *plus, semis=False)
    for nom, x, y in (("build", b, fb), ("check", c, fc)):
        if (x["code"], x["mess"]) != (y["code"], y["mess"]): pb.append(f"{etape} : {nom} diffère : codes {x['code']} et {y['code']}\n--- semé\n{''.join(x['mess'])[:1500]}{x['err'][-600:] if x['code'] != y['code'] else ''}\n--- à froid\n{''.join(y['mess'])[:1500]}")
    if b["code"] == 0 == fb["code"]:
        f = neuf.programmes(profil)
        if sorties != f: pb.append(f"{etape} : un programme diffère\n{differences(sorties, f)}")
        fe = neuf.essais(*plus, semis=False) if not court else None
        if e != fe: pb.append(f"{etape} : les essais diffèrent\n{differences({'test': e}, {'test': fe})}")
    shutil.rmtree(neuf.w + "/target"); os.rename(garde, neuf.w + "/target")
    return semees["faites"], pb

G = {}  # gestes sur (principal, neuf) entre le build du principal et celui du neuf
def geste(titre, attendu=None, **k):
    def f(g): G[titre] = (g, attendu, k); return g
    return f
# `attendu` : crates recompilées au premier build du worktree neuf
TOUJOURS = ["avecenv", "chemin", "ecrit", "genere", "lit", "modeles", "partage", "prog", "pur", "sansdecl"]  # elles citent leur dossier, ou il y a un doute
geste("identique", TOUJOURS)(lambda p, n: None)
geste("espaces et accents", TOUJOURS, nom="un dossier à moi")(lambda p, n: None)
geste("dans le voisin lui-même", TOUJOURS, nom="principal/.travaux/neuf", dedans=True)(lambda p, n: None)
TOUT = 21
geste("target supprimé après coup, puis tout à froid", TOUT)(lambda p, n: (n.cargo("build", "--workspace"), shutil.rmtree(n.w + "/target")))
geste("cargo clean, puis tout à froid", TOUT)(lambda p, n: (n.cargo("build", "--workspace"), n.sh(f"{T}/cargo", "clean")))
geste("cargo clean -p, puis plus rien du voisin", ["bas", "natif", "petit", "prog"])(lambda p, n: (n.cargo("build", "--workspace"), n.sh(f"{T}/cargo", "clean", "-p", "bas")))
geste("les essais d'abord")(lambda p, n: n.essais())
def chaine(p, n):
    t = p.voisin_de(p.d + "-bis"); sh(["git", "worktree", "add", "-q", "--detach", t.d], p.d); t.cargo("build", "--workspace"); t.cargo("check", "--workspace"); shutil.rmtree(p.w + "/target"); os.makedirs(p.w + "/target"); n.voisin = t
geste("voisin lui-même semé, premier disparu", TOUJOURS, disparu=True)(chaine)
for profil, texte in (("debug = 0", "debug = 0"), ("debug = 1", "debug = 1"), ("split-debuginfo", 'split-debuginfo = "unpacked"'), ("strip", 'strip = "debuginfo"'), ("opt-level 1", "opt-level = 1"), ("sans incrémental", "incremental = false"), ("rpath", "rpath = true"), ("panic abort", 'panic = "abort"')):
    geste("profil " + profil, profil_dev=texte)(lambda p, n: None)
geste("lto", plus=["--release"], profil="release", profil_dev="", profil_release='lto = true', court=True)(lambda p, n: None)
geste("lto thin", plus=["--release"], profil="release", profil_dev="", profil_release='lto = "thin"', court=True)(lambda p, n: None)
geste("nom plus long", TOUJOURS, nom="un-worktree-au-nom-bien-plus-long-que-celui-de-son-voisin")(lambda p, n: None)
geste("nom plus court", TOUJOURS, nom="w")(lambda p, n: None)
geste("le nom commence comme celui du voisin", TOUJOURS, nom="principal-2")(lambda p, n: None)
geste("corps privé")(lambda p, n: n.change("rust/bas/src/lib.rs", "x + 1", "x + 5"))
geste("corps générique")(lambda p, n: n.change("rust/bas/src/lib.rs", "    x.unwrap()", "    let y = x;\n    y.unwrap()"))
geste("signature")(lambda p, n: (n.change("rust/bas/src/lib.rs", "pub fn appelle_prive(x: i32)", "pub fn appelle_prive(x: impl Into<i32>)"), n.change("rust/bas/src/lib.rs", "    prive(x)", "    prive(x.into())")))
geste("erreur de type")(lambda p, n: n.change("rust/bas/src/lib.rs", "x + 1", "x + \"1\""))
geste("module supprimé")(lambda p, n: (os.remove(n.w + "/bas/src/module.rs"), n.change("rust/bas/src/lib.rs", "pub mod module;", "pub mod module { pub fn du_module() -> u32 { 8 } }")))
geste("fichier manquant")(lambda p, n: os.remove(n.w + "/bas/src/module.rs"))
geste("module ajouté")(lambda p, n: (n.ecrit("rust/bas/src/autre.rs", "pub fn autre() {}\n"), n.change("rust/bas/src/lib.rs", "pub mod module;", "pub mod module;\npub mod autre;")))
geste("module ambigu")(lambda p, n: (os.mkdir(n.w + "/bas/src/module"), n.ecrit("rust/bas/src/module/mod.rs", "pub fn du_module() -> u32 { 9 }\n")))
geste("module déplacé dans un dossier")(lambda p, n: (os.mkdir(n.w + "/bas/src/module"), os.rename(n.w + "/bas/src/module.rs", n.w + "/bas/src/module/mod.rs")))
geste("include_str! d'un fichier du dépôt")(lambda p, n: n.ecrit("donnees/commun.txt", "commun 2\n"))
geste("même taille, autre contenu, date ancienne")(lambda p, n: (n.ecrit("donnees/commun.txt", "commun 3\n"), os.utime(n.d + "/donnees/commun.txt", (1e9, 1e9))))
geste("dates neuves")(lambda p, n: [os.utime(f) for f in glob.glob(n.w + "/**/*.rs", recursive=True)])
geste("dates très anciennes")(lambda p, n: [os.utime(f, (1e9, 1e9)) for f in glob.glob(n.w + "/**/*.*", recursive=True)])
geste("donnée d'un script")(lambda p, n: n.ecrit("rust/genere/donnees.txt", "données 2\n"))
geste("donnée lointaine d'un script")(lambda p, n: n.ecrit("donnees/loin.txt", "loin 2\n"))
geste("fichier de plus dans le dossier d'un script")(lambda p, n: n.ecrit("rust/pur/table/c", ""))
geste("script sans déclaration")(lambda p, n: n.ecrit("rust/sansdecl/note.txt", "note 2\n"))
geste("fichier lu en cachette par une macro")(lambda p, n: n.ecrit("rust/lit/liste.txt", "liste 2\n"))
geste("macro changée")(lambda p, n: n.change("rust/mac/src/lib.rs", "* 2", "* 3"))
geste("fichier lu en cachette par un script")(lambda p, n: (n.ecrit("rust/pur/cachette.txt", "x")))
geste("voisin modifié, pas recompilé")(lambda p, n: (p.change("rust/bas/src/lib.rs", "x + 1", "x + 9"), p.ecrit("donnees/commun.txt", "commun 9\n"), p.ecrit("rust/genere/donnees.txt", "données 9\n")))
geste("voisin modifié et recompilé")(lambda p, n: (p.change("rust/bas/src/lib.rs", "x + 1", "x + 9"), p.ecrit("donnees/commun.txt", "commun 9\n"), p.ecrit("rust/genere/donnees.txt", "données 9\n"), p.cargo("build", "--workspace")))
geste("voisin recompilé en partie")(lambda p, n: (p.change("rust/bas/src/lib.rs", "x + 1", "x + 9"), p.cargo("build", "-p", "bas")))
geste("voisin recompilé en partie, même code ici")(lambda p, n: [(q.change("rust/bas/src/lib.rs", "x + 1", "x + 9"), q is p and p.cargo("build", "-p", "bas")) for q in (n, p)])
def corrige(*fins):
    def f(p, n):
        for x in fins: p.ecrit("rust/bas/src/lib.rs", x(open(n.w + "/bas/src/lib.rs").read())); r = p.cargo("build", "--workspace"); assert r["code"] == 0, r["err"]
    return f
GRANDI = lambda t: t.replace("x + 1", '{ let y = x * 2; if y > 100000 { panic!("trop {y} {}", x) } let t: Vec<i32> = (0..y % 3).collect(); println!("corrigé {t:?}"); x + 1 }', 1)
geste("voisin corrigé, revenu au même code", TOUJOURS)(corrige(GRANDI, lambda t: t))
geste("voisin corrigé, même code ici")(lambda p, n: (corrige(GRANDI)(p, n), n.ecrit("rust/bas/src/lib.rs", GRANDI(open(n.w + "/bas/src/lib.rs").read()))))
geste("voisin corrigé plusieurs fois")(corrige(GRANDI, lambda t: "// une ligne\n" * 3 + t, lambda t: GRANDI("// deux\n" + t), lambda t: t.replace("x + 1", "x + 9")))
geste("voisin en erreur")(lambda p, n: (p.change("rust/bas/src/lib.rs", "x + 1", "x + \"9\""), p.cargo("build", "--workspace")))
def tue(p, n): p.change("rust/bas/src/lib.rs", "x + 1", "x + 9"); p.cargo("build", "--workspace", tue=0.35)
geste("voisin tué en plein build")(tue)
def occupe(p, n):
    v = open(p.w + "/target/debug/.cargo-build-lock"); fcntl.flock(v, fcntl.LOCK_EX); p.verrou = v
geste("voisin en plein build", occupe=True)(occupe)
def pendant(p, n):
    p.change("rust/bas/src/lib.rs", "x + 1", "x + 9")
    p.enfant = subprocess.Popen([f"{T}/cargo", "build", "--workspace"], cwd=p.w, env=p.env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(0.25)
geste("voisin qui se recompile en même temps", occupe=True)(pendant)
geste("autre RUSTFLAGS chez le voisin")(lambda p, n: (shutil.rmtree(p.w + "/target"), p.cargo("build", "--workspace", plus={"RUSTFLAGS": "-Clinker-features=-lld --cfg autre"})))
geste("voisin compilé sans semis")(lambda p, n: (shutil.rmtree(p.w + "/target"), p.cargo("build", "--workspace", semis=False)))
geste("version changée dans Cargo.toml")(lambda p, n: n.change("rust/chemin/Cargo.toml", '"0.1.0"', '"0.2.0"'))
geste("profil changé")(lambda p, n: n.change("rust/Cargo.toml", "[workspace]", "[profile.dev]\npanic = \"abort\"\n[workspace]"))
geste("release", plus=["--release"], profil="release")(lambda p, n: None)
geste("release, corps privé", plus=["--release"], profil="release")(lambda p, n: n.change("rust/bas/src/lib.rs", "x + 1", "x + 5"))
geste("premier build interrompu")(lambda p, n: n.cargo("build", "--workspace", tue=0.12))
def presque(p, n):
    """un build d'un autre code, tué quand tout est écrit sauf l'empreinte d'un programme ; puis ce code est défait"""
    code = open(n.w + "/petit/src/main.rs").read(); n.ecrit("rust/petit/src/main.rs", code.replace("fn main() {", 'fn main() {\n    println!("AUTRE CODE");', 1)); n.cargo("build", "--workspace")
    f = [f for f in glob.glob(f"{n.w}/target/debug/build/petit/*/fingerprint/*") if re.fullmatch(r"bin-\w+", os.path.basename(f))]; assert len(f) == 1, f
    os.remove(f[0]); n.ecrit("rust/petit/src/main.rs", code)
geste("tué juste avant la fin, sur un autre code")(presque)
geste("build à moitié fait ici, puis semis")(lambda p, n: (n.change("rust/bas/src/lib.rs", "x + 1", "x + 5"), n.cargo("build", "-p", "bas", semis=False)))
geste("check d'abord")(lambda p, n: n.cargo("check", "--workspace"))
geste("check, modification, build")(lambda p, n: (n.cargo("check", "--workspace"), n.change("rust/bas/src/lib.rs", "x + 1", "x + 5")))
def deuxvoisins(p, n):
    t = p.voisin_de(p.d + "-bis"); sh(["git", "worktree", "add", "-q", "--detach", t.d], p.d); t.change("rust/bas/src/lib.rs", "x + 1", "x + 5"); t.cargo("build", "--workspace"); n.change("rust/bas/src/lib.rs", "x + 1", "x + 5"); n.cargo("build", "-p", "petit")
    p.change("rust/milieu/src/lib.rs", "+ 1)", "+ 2)"); n.change("rust/milieu/src/lib.rs", "+ 1)", "+ 2)"); p.cargo("build", "--workspace")
geste("deux voisins, pris l'un après l'autre")(deuxvoisins)

def monde(base):
    """un CARGO_HOME avec un registre plein de crates piégées, celui de l'essai du magasin"""
    sys.path.insert(0, ICI + "/../magasin"); from registre import registre
    os.makedirs(base + "/home"); registre(base + "/registre"); open(base + "/home/config.toml", "w").write(f'[source.crates-io]\nreplace-with = "ici"\n[source.ici]\nlocal-registry = "{base}/registre"\n')
    return dict(ENV, CARGO_HOME=base + "/home")
def avec_registre(p):
    from registre import CRATES, manifeste
    noms = ["cliente", "haute", "dehors", "evadee", "exigeante", "curieuse", "native2"]; c = CRATES["liseuse"]; d = p.d + "/rustine/liseuse"; os.makedirs(d + "/src")
    open(d + "/Cargo.toml", "w").write(manifeste("liseuse", c)); open(d + "/src/lib.rs", "w").write(c["src"]); p.change("rust/Cargo.toml", "[workspace]", '[patch.crates-io]\nliseuse = { path = "../rustine/liseuse" }\n[workspace]')
    p.ecrit("rust/prog/Cargo.toml", open(p.w + "/prog/Cargo.toml").read() + "".join(f'{n} = "1"\n' for n in noms)); p.ecrit("rust/milieu/Cargo.toml", open(p.w + "/milieu/Cargo.toml").read() + 'feuille = "1"\nmacros = "1"\n')
    p.change("rust/prog/src/main.rs", "    // registre", '    println!("{} | {} | {} | {} | {} | {} | {}", cliente::V, haute::v(), dehors::V, evadee::v(), exigeante::V, curieuse::V, native2::v());')
    p.ecrit("rust/milieu/src/lib.rs", open(p.w + "/milieu/src/lib.rs").read() + "\n#[derive(macros::Nom)] pub struct Deci;\npub fn du_registre() -> u32 { feuille::double(feuille::valeur()) + macros::trois!() }\n")

def cas(nom):
    g, attendu, k = G[nom]; base = tempfile.mkdtemp(prefix="semis-", dir=o.ou); pb = []; plus = k.get("plus", []); profil = k.get("profil", "debug")
    try:
        p = Arbre(base + "/principal", env=monde(base) if o.magasin else ENV); shutil.copytree(ICI + "/modele", p.d); o.magasin and avec_registre(p); p.ecrit(".gitignore", "target\n.travaux\ndist\n"); p.ecrit("rust/Cargo.toml", open(p.w + "/Cargo.toml").read() + (f"\n[profile.dev]\n{k['profil_dev']}\n" if k.get("profil_dev") else "") + (f"\n[profile.release]\n{k['profil_release']}\n" if k.get("profil_release") else ""))
        sh(["git", "init", "-q"], p.d); sh(["git", "add", "-A"], p.d)
        r = sh(["git", "commit", "-qm", "x"], p.d); assert r.returncode == 0, r.stderr
        for q in ("build", "check"): r = p.cargo(q, "--workspace", *plus); assert r["code"] == 0, r["err"] + "".join(r["mess"])
        if not k.get("court"): p.essais(*plus)
        n = p.voisin_de(f"{base}/{k.get('nom', 'neuf')}"); r = sh(["git", "worktree", "add", "-q", "--detach", n.d], p.d); assert r.returncode == 0, r.stderr
        g(p, n); avant = None if k.get("occupe") else p.empreinte(); progs = None if k.get("occupe") or k.get("disparu") else p.programmes(profil)
        faites, x = compare(n, p, "neuf", profil, plus, k.get("court")); pb += x; premier = faites
        if o.magasin and isinstance(attendu, list): attendu = sorted(attendu + ["evadee"] * (nom != "cargo clean -p, puis plus rien du voisin"))  # son script écrit à côté du programme : ni magasin, ni semis
        if attendu is not None and (faites != attendu if isinstance(attendu, list) else len(faites) < attendu): pb.append(f"recompile {faites} au lieu de {attendu}")
        if k.get("court"): return nom, premier, [], pb
        if getattr(p, "enfant", None): p.enfant.wait()
        if getattr(p, "verrou", None): p.verrou.close()
        # une modification ici, puis encore une sans le voisin
        if "x + 1\n" in open(n.w + "/bas/src/lib.rs").read(): n.change("rust/bas/src/lib.rs", "x + 1\n", "x + 21\n")
        else: n.ecrit("rust/bas/src/lib.rs", open(n.w + "/bas/src/lib.rs").read() + "\npub fn de_plus() {}\n")
        ensuite, x = compare(n, p, "modifié", profil, plus); pb += x
        if avant is not None:
            if avant != p.empreinte(): e = p.empreinte(); pb.append(f"le voisin a changé : {[f for f in {*avant, *e} if avant.get(f) != e.get(f)][:5]}")
            if progs is not None and progs != p.programmes(profil): pb.append("les programmes du voisin ont changé")
        shutil.rmtree(p.w); n.ecrit("rust/milieu/src/lib.rs", open(n.w + "/milieu/src/lib.rs").read() + "\npub fn de_plus() {}\n"); _, x = compare(n, None, "voisin supprimé", profil, plus); pb += x
        for d, _, fs in os.walk(base + "/home/magasin"):  # commun à tous : rien n'y dit où est un projet
            for f in fs:
                t = open(f"{d}/{f}", "rb").read()
                if any(x.d.encode() + b"/" in t for x in (p, n)): pb.append(f"dans le magasin, {d[len(base):]}/{f} cite un worktree")
        return nom, premier, ensuite, pb
    except Exception as e:
        import traceback
        return nom, [], [], pb + [traceback.format_exc()[-1800:]]
    finally:
        if not o.garde: shutil.rmtree(base, ignore_errors=True)
        else: print(nom, base)
if __name__ == "__main__":
    noms = [n for n in G if o.k in n]; mauvais = 0; t = time.monotonic()
    with concurrent.futures.ThreadPoolExecutor(o.j) as ex:
        for nom, premier, ensuite, pb in ex.map(cas, noms):
            print(f"{nom:46} {len(premier):2} {' '.join(premier):60} puis {len(ensuite)}  {'ÉCHEC' if pb else 'OK'}", flush=True); mauvais += bool(pb)
            for p in pb: print("   ", p.replace("\n", "\n      ")[:2600], flush=True)
    j = open(JOURNAL).read() if os.path.exists(JOURNAL) else ""; print("raccord : {} programmes corrigés, {} reliés en entier, {} comparés".format(*(len(re.findall(rf"^[^\n]*\t{x}\t", j, re.M)) for x in ("patched", "linked", "same")))); os.path.exists(JOURNAL) and os.remove(JOURNAL)
    print(f"{len(noms)} cas, {mauvais} en échec, {time.monotonic() - t:.0f} s"); sys.exit(bool(mauvais))
