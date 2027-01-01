#!/usr/bin/env python3
"""Les limites de profondeur : même réponse que l'officiel, quel que soit le nombre de fils.

usage : profondeur.py <chaîne à essayer> <chaîne officielle> [--passes n] [--fils 1,2,6,12] [--genre motif] [--places n]

rustc refuse un type trop emboîté, ou une preuve trop profonde, au-delà de `recursion_limit`. Mais ce qu'il a déjà calculé ne compte
plus : la réponse dépend donc de l'ordre dans lequel il rencontre les choses. Un fil d'appoint qui calcule d'avance change cet ordre.

Chaque programme emboîte N choses, avec N juste sous la limite, dessus, juste après et bien après, déclarées dans trois ordres,
avec trois limites. D'autres se citent en rond. On compare les messages (en JSON, avis de fichiers compris) et le code de sortie. Un programme accepté doit en plus donner
la même bibliothèque qu'avec un seul fil. Le mode « suite » part d'une première compilation d'un programme sans la partie profonde.
"""
import argparse, concurrent.futures, hashlib, itertools, json, os, pathlib, re, shutil, subprocess, sys, tempfile

p = argparse.ArgumentParser()
p.add_argument("chaine")
p.add_argument("officiel")
p.add_argument("--passes", type=int, default=3)
p.add_argument("--fils", default="1,2,6,12")
p.add_argument("--genre", default="")
p.add_argument("--places", type=int, default=4)
p.add_argument("--montre", action="store_true")
a = p.parse_args()
for c in (a.chaine, a.officiel):
    if not (pathlib.Path(c).expanduser() / "bin/rustc").exists():
        sys.exit(f"pas de rustc dans {c}")
FILS = [int(n) for n in a.fils.split(",")]


def rustc(chaine):
    c = pathlib.Path(chaine).expanduser().absolute()
    return str(c / "bin/rustc" if c.is_dir() else c)


# Chaque genre rend des morceaux numérotés : le morceau k dépend du morceau k-1.
def structures(k):
    return f"pub struct S{k}(pub S{k-1}, pub u8);" if k else "pub struct S0(pub u16);"


def enums(k):
    return f"pub enum S{k} {{ A(S{k-1}), B(u32), C }}" if k else "pub enum S0 { A(u8), B }"


def tuples(k):
    return f"pub type S{k} = (S{k-1}, u8);" if k else "pub type S0 = (u8, u16);"


def tableaux(k):
    return f"pub struct S{k}(pub [S{k-1}; 1], pub u8);" if k else "pub struct S0(pub u16);"


def generiques(k):
    if not k:
        return "pub struct G<T>(pub T, pub u8);\npub type S0 = u16;"
    return f"pub type S{k} = G<S{k-1}>;"


def constantes(k):
    return f"pub const C{k}: usize = core::mem::size_of::<[u8; C{k-1}]>() + 1;" if k else "pub const C0: usize = 1;"


def par_valeur(k):
    return f"pub fn f{k}(s: S{k}) -> usize {{ let t = s; core::mem::size_of_val(&t) }}"


def par_envoi(k):
    return f"pub fn e{k}() {{ envoie::<S{k}>() }}"


def traits(k):
    if not k:
        return ("pub trait Tr { type A; fn n(&self) -> usize; }\npub struct W<T>(pub T);\n"
                "impl Tr for u16 { type A = u8; fn n(&self) -> usize { 0 } }\n"
                "impl<T: Tr> Tr for W<T> { type A = (T::A,); fn n(&self) -> usize { 1 + self.0.n() } }\n"
                "pub type S0 = u16;")
    return f"pub type S{k} = W<S{k-1}>;"


def fermetures(k):
    return f"pub fn g{k}() -> impl Fn() -> usize {{ let f = g{k-1}(); move || f() + 1 }}" if k else \
        "pub fn g0() -> impl Fn() -> usize { let n = 3usize; move || n }"


def futurs(k):
    return f"pub async fn a{k}(n: u8) -> u8 {{ let m = n; a{k-1}(m).await + m }}" if k else "pub async fn a0(n: u8) -> u8 { n }"


# Ceux-là se citent les uns les autres, par références : un gros cycle, où la profondeur dépend de l'ordre de visite.
def recursifs(k, n):
    vers = sorted({(k + 1) % (n + 1), (k * 7 + 3) % (n + 1), (k * 13 + 5) % (n + 1)}, key=lambda v: (v * 31 + k) % 17)
    return f"pub struct S{k}({', '.join(f'pub &\'static S{v}' for v in vers)}, pub u8);"


def melanges(k, n):
    """De petits cycles enfilés les uns derrière les autres."""
    suite = f", pub &'static S{k-4}" if k >= 4 else ""
    return f"pub struct S{k}(pub &'static S{k // 4 * 4 + (k + 1) % 4 if k // 4 * 4 + (k + 1) % 4 <= n else k // 4 * 4}{suite}, pub u8);"


def etoiles(k, n):
    """Un long chemin, et des raccourcis qui le font visiter par le milieu."""
    return f"pub struct S{k}(pub &'static S{(k * 5) % (n + 1)}, pub &'static S{max(k - 1, 0)}, pub &'static S{(k + n // 2) % (n + 1)}, pub u8);"


ENVOI = "pub fn envoie<T: Send + Sync + Unpin>() {}\n"
# nom : (morceau, usage d'un morceau, entête)
GENRES = {
    "structures": (structures, par_valeur, ""),
    "enums": (enums, par_valeur, ""),
    "tuples": (tuples, par_valeur, ""),
    "tableaux": (tableaux, par_valeur, ""),
    "generiques": (generiques, par_valeur, ""),
    "constantes": (constantes, lambda k: f"pub fn f{k}() -> [u8; C{k}] {{ [0; C{k}] }}", ""),
    "fermetures": (fermetures, lambda k: f"pub fn f{k}() -> usize {{ let g = g{k}(); g() }}", ""),
    "envoi": (structures, par_envoi, ENVOI),
    "envoi-generiques": (generiques, par_envoi, ENVOI),
    "envoi-enums": (enums, par_envoi, ENVOI),
    "futurs": (futurs, lambda k: f"pub fn f{k}() {{ envoie_f(a{k}(1)) }}", "pub fn envoie_f<T: Send + Future<Output = u8>>(_: T) {}\n"),
    "envoi-recursifs": (recursifs, par_envoi, ENVOI),
    "envoi-melanges": (melanges, par_envoi, ENVOI),
    "envoi-etoiles": (etoiles, par_envoi, ENVOI),
    "traits": (traits, lambda k: f"pub fn f{k}(s: &S{k}) -> usize {{ exige(s) }}", "pub fn exige<T: Tr>(t: &T) -> usize { t.n() }\n"),
    "projections": (traits, lambda k: f"pub fn f{k}(s: <S{k} as Tr>::A) -> usize {{ core::mem::size_of_val(&s) }}", ""),
    "clone": (lambda k: "#[derive(Clone, Debug, PartialEq)]\n" + structures(k), lambda k: f"pub fn f{k}(s: &S{k}) -> S{k} {{ s.clone() }}", ""),
}


# Un seul corps, qu'on modifie : tout le reste de la crate vient de la session précédente.
def nid(n, dedans):
    return "W(" * n + dedans + ")" * n


CORPS = {
    "debug": lambda n: f"let x = {nid(n, '0u8')}; format!(\"{{x:?}}\").len()",
    "const": lambda n: f"{nid(n, '0u8')}.p()",
    "taille": lambda n: f"std::mem::size_of_val(&{nid(n, 'String::new()')})",
    "clone": lambda n: f"let x = {nid(n, 'vec![1u8]')}; x.clone(); 1",
    "boite": lambda n: "let x = " + "Box::new(" * n + "1u8" + ")" * n + "; 1",
    "fermeture": lambda n: "let f0 = || 1usize; " + " ".join(f"let f{i + 1} = move || f{i}();" for i in range(n)) + f" f{n}()",
    "tuple": lambda n: "let x = " + "(" * n + "1u8" + ",)" * n + "; std::mem::size_of_val(&x)",
}
DEBUT_CORPS = ("#[derive(Debug, Clone)] pub struct W<T>(pub T);\npub trait P { const N: usize; fn p(&self) -> usize { Self::N } }\n"
               "impl P for u8 { const N: usize = 0; }\nimpl<T: P> P for W<T> { const N: usize = T::N + 1; }\n"
               + "".join(f"pub fn voisine{i}(x: u32) -> String {{ let v = vec![W(x), W(x + {i})]; format!(\"{{v:?}}\") }}\n" for i in range(5)))


def programme(genre, n, ordre, limite, profond=True):
    if genre.startswith("corps-"):
        corps = CORPS[genre[6:]](n) if profond else "1"
        return f'#![recursion_limit = "{limite}"]\n#![allow(unused)]\n{DEBUT_CORPS}pub fn f() -> usize {{\n    {corps}\n}}\n'
    morceau, usage, entete = GENRES[genre]
    # Les usages sont espacés : sinon tout est déjà connu quand on arrive au plus profond.
    pas = max(1, n // 7)
    usages = [k for k in range(0, n + 1) if k % pas == 0 or k == n]
    if not profond:
        usages = [k for k in usages if k <= n // 2]
    tous = (lambda k: morceau(k, n)) if morceau.__code__.co_argcount == 2 else morceau
    lignes = [tous(k) for k in range(n + 1)]
    emplois = [usage(k) for k in usages]
    if ordre == "petit d'abord":
        corps = lignes + emplois
    elif ordre == "grand d'abord":
        corps = lignes[::-1] + emplois[::-1]
    else:  # mélangé, toujours pareil
        cle = lambda s: hashlib.md5(s.encode()).digest()
        corps = sorted(lignes, key=cle) + sorted(emplois, key=cle)
    tete = f'#![recursion_limit = "{limite}"]\n' if limite != 128 else ""
    return tete + "#![allow(unused, dead_code)]\n" + entete + "\n".join(corps) + "\n"


def membres(biblio):
    """Empreinte du contenu, sans ce qui change à chaque lancement dans le nom des objets."""
    octets, i, noms, vus = biblio.read_bytes(), 8, b"", []
    while i + 60 <= len(octets):
        nom, taille = octets[i:i + 16].strip(), int(octets[i + 48:i + 58])
        corps = octets[i + 60:i + 60 + taille]
        i += 60 + taille + taille % 2
        if nom == b"//":
            noms = corps
        elif nom not in (b"/", b"/SYM64/"):
            if nom[:1] == b"/":
                nom = noms[int(nom[1:]):].split(b"/\n")[0]
            nom = re.sub(rb"\.[^.]+\.rcgu", b".rcgu", nom).decode().rstrip("/")
            if nom == "lib.rmeta-link":  # Il cite les autres par leur nom, et finit par une empreinte de tout ça.
                corps = b"%d octets" % len(corps)
            vus.append((nom, hashlib.sha256(corps).hexdigest()[:16]))
    return tuple(vus)


def compile(chaine, source, dossier, fils, avant=None):
    """Rend (code, messages, empreinte de la bibliothèque)."""
    shutil.rmtree(dossier, ignore_errors=True)
    (dossier / "sortie").mkdir(parents=True)
    fichier = dossier / "essai.rs"
    env = dict(os.environ)
    env.pop("RUSTC_JOBS_FRONTEND", None)
    if fils:
        env["RUSTC_JOBS_FRONTEND"] = str(fils)
    cmd = [rustc(chaine), "--crate-name", "essai", "--edition", "2024", "--crate-type", "lib", "essai.rs", "--error-format=json",
           "--json=artifacts,diagnostic-rendered-ansi", "--emit=dep-info,metadata,link", "-Cdebuginfo=1", "-Cembed-bitcode=no",
           "-Cincremental=inc", "--out-dir", "sortie"]
    for texte in ([avant] if avant else []) + [source]:
        fichier.write_text(texte)
        r = subprocess.run(cmd, cwd=dossier, env=env, capture_output=True, timeout=600)
    messages = r.stderr.decode(errors="replace") + r.stdout.decode(errors="replace")
    # Le numéro de ces fichiers dépend de la version du compilateur.
    messages = re.sub(r"long-type-\d+", "long-type-N", messages)
    messages = re.sub(r"/rustc/[\w.]+/library/", "library/", messages)
    biblio = dossier / "sortie/libessai.rlib"
    empreinte = membres(biblio) if r.returncode == 0 and biblio.exists() else None
    restes = sorted(re.sub(r"long-type-\d+", "long-type-N", f.name) for f in (dossier / "sortie").iterdir())
    sessions = [d for c in (dossier / "inc").glob("*") for d in c.iterdir() if d.is_dir() and not d.name.endswith("-working")] \
        if (dossier / "inc").exists() else []
    return r.returncode, messages, empreinte, restes, len(sessions)


def sens(messages, code):
    """Une ligne qui dit de quoi il s'agit."""
    for ligne in messages.splitlines():
        try:
            m = json.loads(ligne)
        except ValueError:
            return ligne[:90]
        if m.get("level") == "error":
            return f"{code} {(m.get('code') or {}).get('code', '')} {m['message'][:80]}"
    return f"{code} accepté"


def plante(messages):
    return "we would appreciate a bug report" in messages


def difference(seul, vu):
    if seul[3:] != vu[3:]:
        return f"{seul[3:]} puis {vu[3:]}"
    un, autre = dict(seul[2]), dict(vu[2])
    return "objets différents : " + ", ".join(sorted(n for n in un.keys() | autre.keys() if un.get(n) != autre.get(n)) or ["ordre"])[:200]


def essaie(cas):
    genre, limite, n, ordre, suite = cas
    change = ""
    source = programme(genre, n, ordre, limite)
    avant = programme(genre, n, ordre, limite, profond=False) if suite else None
    racine = pathlib.Path(tempfile.mkdtemp(prefix="profondeur-", dir=a_dossier))
    rates = []
    try:
        if suite:
            froid = compile(a.officiel, source, racine / "o", 0)
        officiel = compile(a.officiel, source, racine / "o", 0, avant)
        if suite and froid[:2] != officiel[:2]:
            change = f"{sens(froid[1], froid[0])} -> {sens(officiel[1], officiel[0])}"
        seul = None
        for fils in FILS:
            for passe in range(1 if fils == 1 else a.passes):
                # Le même dossier que l'officiel : les messages contiennent des chemins.
                vu = compile(a.chaine, source, racine / "o", fils, avant)
                if fils == 1:
                    seul = vu
                if plante(officiel[1]) and plante(vu[1]) and vu[0] == officiel[0]:
                    continue  # L'officiel plante aussi, et le message cite la version.
                if vu[:2] != officiel[:2]:
                    rates.append((fils, passe, sens(officiel[1], officiel[0]), sens(vu[1], vu[0]), officiel[1], vu[1]))
                elif seul and vu[2:] != seul[2:]:
                    rates.append((fils, passe, "même bibliothèque qu'à un fil", difference(seul, vu), str(seul), str(vu)))
        return cas, sens(officiel[1], officiel[0]), rates, change
    finally:
        shutil.rmtree(racine, ignore_errors=True)


def tous():
    for genre, limite, suite in itertools.product(GENRES, (128, 10, 40), (False, True)):
        if not re.search(a.genre, genre):
            continue
        tailles = (limite - 2, limite, limite + 2, limite + limite // 5)
        if GENRES[genre][0].__code__.co_argcount == 2:  # Là, un type de plus n'est pas un niveau de plus.
            tailles = (limite // 3, limite // 2, limite, limite * 2)
        for n in tailles:
            if suite and n not in (tailles[1], tailles[3]):
                continue
            for ordre in ("petit d'abord", "grand d'abord", "mélangé"):
                yield genre, limite, n, ordre, suite
    for genre, limite, suite in itertools.product(CORPS, (24, 64, 128), (False, True)):
        if re.search(a.genre, "corps-" + genre):
            for n in sorted({limite // 3, limite // 2 - 1, limite // 2, limite - 4, limite - 2, limite - 1, limite, limite + 1, limite + 2, limite * 2}):
                yield "corps-" + genre, limite, n, "un corps", suite


a_dossier = os.environ.get("TMPDIR", "/tmp")
nombre = mauvais = changeants = 0
reponses, par_cas = {}, {}
with concurrent.futures.ThreadPoolExecutor(a.places) as places:
    for cas, reponse, rates, change in places.map(essaie, tous()):
        nombre += 1
        if change:
            changeants += 1
            print(f"note : l'officiel change d'avis entre froid et second build, {cas[0]}, {cas[2]} niveaux pour {cas[1]}, {cas[3]} : {change}")
        cle = (cas[0], "plante" if plante(reponse) else "accepté" if reponse.endswith("accepté") else "erreur")
        reponses[cle] = reponses.get(cle, 0) + 1
        if rates:
            mauvais += 1
            genre, limite, n, ordre, suite = cas
            fils = sorted({r[0] for r in rates})
            print(f"RATÉ {genre}, {n} niveaux pour une limite de {limite}, {ordre}{', suite' if suite else ''} : {len(rates)} passes, fils {fils}")
            for attendu, obtenu in sorted({(r[2], r[3]) for r in rates}):
                print(f"     attendu : {attendu}\n     obtenu  : {obtenu}")
            if a.montre:
                print(rates[0][4], "\n-----\n", rates[0][5])
            sys.stdout.flush()
for genre in [*GENRES, *("corps-" + c for c in CORPS)]:
    if re.search(a.genre, genre):
        print(f"  {genre} : l'officiel en accepte {reponses.get((genre, 'accepté'), 0)}, en refuse {reponses.get((genre, 'erreur'), 0)}, plante sur {reponses.get((genre, 'plante'), 0)}")
print(f"{nombre} programmes, {mauvais} ratés, {changeants} où l'officiel change d'avis au second build, fils {FILS}, {a.passes} passes")
sys.exit(1 if mauvais or not nombre else 0)
