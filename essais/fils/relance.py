#!/usr/bin/env python3
"""rustc qui se relance avec un seul fil (voir profondeur.py) : rien ne doit rester du premier passage.

usage : relance.py <chaîne à essayer> <chaîne officielle> [passes]

Des programmes acceptés par l'officiel, mais assez profonds pour que les fils d'appoint ne suffisent plus. La relance a lieu pendant la vérification, ou
à la génération, donc après l'annonce du .rmeta. On vérifie : mêmes messages que l'officiel, une seule fois, avis de fichiers compris ; mêmes fichiers
qu'avec un fil ; une seule session incrémentale, sans dossier à moitié écrit ; tous les jetons rendus ; la compilation suivante repart de la session ;
la même chose par Cargo, avec des crates qui attendent le .rmeta ; et `rustc -`, qu'on ne peut pas relire.
"""
import fcntl, json, os, pathlib, re, shutil, subprocess, sys, tempfile

chaine, officiel = (pathlib.Path(c).expanduser().absolute() for c in sys.argv[1:3])
PASSES = int(sys.argv[3]) if len(sys.argv) > 3 else 5
D = pathlib.Path(tempfile.mkdtemp(prefix="relance-"))
JETONS = 7
fait = rates = 0
N = 120  # sous la limite de 128, mais au-delà des trois quarts

DEBUT = "pub mod a { pub fn f() { let inutile = 1; } }\n"  # un avertissement avant
FIN = "\npub fn z() { let inutile_aussi = 2; }\n"
# Une fois la crate vérifiée, seule la génération calcule la taille de ces types.
GENERATION = DEBUT + "pub struct G<T>(pub T, pub u8);\npub type S0 = u16;\n" + "\n".join(f"pub type S{k} = G<S{k-1}>;" for k in range(1, N)) + \
    "\npub fn taille<T: 'static>() -> usize { let f = |x: Option<&T>| x.map_or(0, |x| size_of_val(x)); f(None) + size_of::<Option<T>>() }\n" + \
    f"pub fn profond() -> usize {{ taille::<S{N-1}>() }}" + FIN
VERIFICATION = DEBUT + "\n".join(f"pub struct S{k}(pub S{k-1}, pub u8);" for k in range(N - 1, 0, -1)) + "\npub struct S0(pub u16);\n" + \
    f"pub fn profond(s: S{N-1}) -> usize {{ let t = s; size_of_val(&t) }}" + FIN
ENVOI = DEBUT + "pub fn envoie<T: Send>() {}\n" + "\n".join(f"pub struct S{k}(pub S{k-1}, pub u8);" for k in range(N - 1, 0, -1)) + \
    f"\npub struct S0(pub u16);\npub fn profond() -> usize {{ envoie::<S{N-1}>(); 3 }}" + FIN
# Ici, seul le code machine en a besoin : le .rmeta est déjà annoncé, et d'autres crates se compilent avec.
APRES = DEBUT + "pub struct G<T>(pub T, pub u8);\npub type S0 = u16;\n" + "\n".join(f"pub type S{k} = G<S{k-1}>;" for k in range(1, N)) + \
    f"\n#[inline(never)] fn avance<T>(x: *const T) -> *const T {{ x.wrapping_add(3) }}\npub fn profond(x: usize) -> usize {{ avance(x as *const S{N-1}) as usize }}" + FIN
PROGRAMMES = {"après le .rmeta": APRES, "génération": GENERATION, "vérification": VERIFICATION, "envoi": ENVOI}


def dit(ok, nom, detail=""):
    global fait, rates
    fait += 1
    rates += not ok
    if not ok or "-v" in sys.argv:
        print(("ok   " if ok else "RATÉ ") + nom + (f" : {detail}" if detail else ""), flush=True)


def environnement(fils, journal=None):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("CARGO", "RUST", "MAKE", "MFLAGS"))}
    env |= {"CARGO_BUILD_RUSTC_WRAPPER": "", "CARGO_MAGASIN": "0", "CARGO_SEMIS": "0", "CARGO_TERM_COLOR": "never"}
    if fils:
        env["RUSTC_JOBS_FRONTEND"] = str(fils)
    if journal:
        env["RUSTC_LOG"] = "rustc_driver_impl=info"
    return env


def sous_make(cmd, env, **plus):
    """Lance la commande comme le ferait make, et rend (résultat, jetons rendus)."""
    r, w = os.pipe()
    os.write(w, b"+" * JETONS)
    env = env | {"MAKEFLAGS": f"-j{JETONS + 1} --jobserver-auth={r},{w}"}
    q = subprocess.run(cmd, env=env, pass_fds=(r, w), capture_output=True, text=True, timeout=300, **plus)
    fcntl.fcntl(r, fcntl.F_SETFL, os.O_NONBLOCK)
    try:
        rendus = len(os.read(r, 1000))
    except BlockingIOError:
        rendus = 0
    os.close(r), os.close(w)
    return q, rendus


def fichiers(dossier):
    """Ce qu'il y a dans un dossier, sans les noms qui changent à chaque fois."""
    vus = []
    for racine, _, noms in os.walk(dossier):
        for nom in noms:
            chemin = os.path.relpath(os.path.join(racine, nom), dossier)
            vus.append(re.sub(r"s-[0-9a-z]+-[0-9a-z]+", "s-X", re.sub(r"(?<=essai\.)[0-9a-z]+(?=\.rcgu)|(?<=-)[0-9a-z]{20,}", "X", chemin)))
    return sorted(vus)


def rustc(source, fils, tc, inc=True, neuf=True, journal=None, plus=()):
    d = D / "r"
    if neuf:
        shutil.rmtree(d, True)
        (d / "o").mkdir(parents=True)
    (d / "essai.rs").write_text(source)
    cmd = [str(tc / "bin/rustc"), "--crate-name", "essai", "--edition", "2024", "--crate-type", "lib", "essai.rs", "--error-format=json",
           "--json=artifacts,diagnostic-rendered-ansi,future-incompat", "--emit=dep-info,metadata,link", "-Cembed-bitcode=no", "--out-dir", "o", *plus]
    q, rendus = sous_make(cmd + (["-Cincremental=i"] if inc else []), environnement(fils, journal), cwd=d)
    return q, rendus, fichiers(d)


def direct():
    for nom, source in PROGRAMMES.items():
        for mode in ("incrémental", "à neuf", "optimisé"):
            inc, plus = mode == "incrémental", ["-Copt-level=3"] if mode == "optimisé" else []
            genre = f"{nom}, {mode}"
            q, _, _ = rustc(source, 6, chaine, inc, journal=True, plus=plus)
            n = q.stderr.count("starting over")
            dit(n == 1, f"{genre} : se relance une fois", f"{n} fois")
            if nom == "après le .rmeta":
                dit(q.stderr.find("libessai.rmeta") < q.stderr.find("starting over"), f"{genre} : le .rmeta est annoncé avant")
            o, _, _ = rustc(source, 0, officiel, inc, plus=plus)
            s, _, restes_seul = rustc(source, 1, chaine, inc, plus=plus)
            dit(o.returncode == 0 and (s.returncode, s.stderr) == (0, o.stderr), f"{genre} : un fil comme l'officiel", s.stderr[:300])
            for fils in (2, 6, 12):
                for _ in range(PASSES):
                    q, rendus, restes = rustc(source, fils, chaine, inc, plus=plus)
                    dit((q.returncode, q.stderr, q.stdout) == (o.returncode, o.stderr, o.stdout), f"{genre}, {fils} fils : messages", q.stderr[:300])
                    dit(rendus == JETONS, f"{genre}, {fils} fils : jetons", f"{rendus} sur {JETONS}")
                    dit(restes == restes_seul, f"{genre}, {fils} fils : fichiers", str(sorted(set(restes) ^ set(restes_seul))[:6]))
                if inc:
                    q, rendus, _ = rustc(source + "// fin\n", fils, chaine, neuf=False)
                    dit(q.returncode == 0 and q.stderr == o.stderr and rendus == JETONS, f"{genre}, {fils} fils : compilation suivante", q.stderr[:300])
                    faux = source + 'pub fn erreur() -> u8 { "x" }\n'
                    q, _, _ = rustc(faux, fils, chaine, neuf=False)
                    x, _, _ = rustc(faux, 0, officiel)
                    dit((q.returncode, q.stderr) == (x.returncode, x.stderr), f"{genre}, {fils} fils : puis une erreur", q.stderr[:300])


def entree():
    for tc, fils in ((officiel, 0), (chaine, 6)):
        q = subprocess.run([str(tc / "bin/rustc"), "--crate-type=lib", "--edition=2024", "-", "--emit=metadata", "--out-dir", str(D)], input=VERIFICATION,
                           env=environnement(fils), capture_output=True, text=True)
        attendu = (q.returncode, q.stderr) if tc == officiel else attendu
    dit((q.returncode, q.stderr) == attendu, "source sur l'entrée", q.stderr[:300])


def cargo():
    d = D / "c"
    for c in ("profond", "haut1", "haut2", "haut3"):
        (d / c / "src").mkdir(parents=True)
        dep = 'bavarde = { path = "../bavarde" }\n' if c == "profond" else 'profond = { path = "../profond" }\n'
        (d / c / "Cargo.toml").write_text(f'[package]\nname = "{c}"\nversion = "0.1.0"\nedition = "2024"\n[dependencies]\n{dep}')
        (d / c / "src/lib.rs").write_text(f"pub fn h() -> usize {{ let inutile = 1; profond::a::f(); {len(c)} }}\n")
    (d / "Cargo.toml").write_text('[workspace]\nresolver = "3"\nmembers = ["bavarde", "profond", "haut1", "haut2", "haut3"]\n')
    (d / "bavarde/src").mkdir(parents=True)
    (d / "bavarde/Cargo.toml").write_text('[package]\nname = "bavarde"\nversion = "0.1.0"\nedition = "2024"\n[lib]\nproc-macro = true\n')
    (d / "bavarde/src/lib.rs").write_text("use proc_macro::TokenStream;\n#[proc_macro] pub fn parle(_: TokenStream) -> TokenStream { eprintln!(\"JE PARLE\"); println!(\"MOI AUSSI\"); "
                                          "std::fs::write(\"/dev/null\", \"x\").unwrap(); \"pub fn dite() {}\".parse().unwrap() }\n")

    def construit(tc, fils, image):
        # Le même dossier pour tous : les messages contiennent des chemins.
        env = environnement(fils) | {"RUSTC": str(tc / "bin/rustc")} | ({"RUSTC_IMAGE": "1"} if image else {})
        q, rendus = sous_make([str(officiel / "bin/cargo") if tc == officiel else str(tc / "bin/cargo"), "build", "--offline", "--message-format=json"], env, cwd=d)
        vus = []
        for ligne in q.stdout.splitlines():
            if not ligne.startswith("{"):
                vus.append(ligne)
                continue
            m = json.loads(ligne)
            vus.append(re.sub(r"-[0-9a-f]{16}|[0-9a-f]{16}(?=/out)", "", json.dumps(m.get("message", m.get("reason")), sort_keys=True)))
        vus += ["JE PARLE"] * q.stderr.count("JE PARLE")
        return q, rendus, sorted(vus)

    for nom, source in PROGRAMMES.items():
        (d / "profond/src/lib.rs").write_text(source + "\nbavarde::parle!{}\n")
        shutil.rmtree(d / "target", True)
        o, _, attendu = construit(officiel, 0, False)
        dit(o.returncode == 0, f"cargo, {nom} : l'officiel l'accepte", o.stderr[-400:])
        for image in (False, True):
            for fils in (1, 6):
                for _ in range(1 if fils == 1 else PASSES):
                    shutil.rmtree(d / "target", True)
                    q, rendus, vus = construit(chaine, fils, image)
                    titre = f"cargo, {nom}, {fils} fils{', image' if image else ''}"
                    dit(q.returncode == 0 and vus == attendu, f"{titre} : messages", q.stderr[-400:] + str([v for v in vus if v not in attendu][:2]))
                    dit(rendus == JETONS, f"{titre} : jetons", f"{rendus} sur {JETONS}")
                    moitie = [f for f in fichiers(d / "target") if "-working" in f or "/rmeta" in f]
                    dit(not moitie, f"{titre} : rien d'à moitié écrit", str(moitie[:5]))
                    q, _, _ = construit(chaine, fils, image)
                    dit("Compiling" not in q.stderr and q.returncode == 0, f"{titre} : rien à refaire ensuite", q.stderr[-300:])


try:
    direct()
    entree()
    cargo()
finally:
    shutil.rmtree(D, True)
print(f"{fait} contrôles, {rates} ratés")
sys.exit(bool(rates) or not fait)
