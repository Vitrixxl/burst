#!/usr/bin/env python3
"""coupure.py <chaîne> [-j N] [-k filtre] [--release] [--hasard N [--graine G]] : un build incrémental doit donner la même chose qu'à froid.

Pour chaque modification de CAS, dans une copie du petit espace de travail `modele` (bas <- milieu <- haut <- prog, et une macro) :
  1. build, modification, build incrémental : le programme (sorties, lignes des paniques et des piles) et les messages du compilateur
     sont ceux d'un build à froid ; la même chose avec `cargo check` ;
  2. un build de plus ne recompile rien ;
  3. chaque crate sautée, recompilée de force, redonne les mêmes fichiers objets à l'octet près ;
  4. la modification défaite, le programme est celui du début.
`--hasard` enchaîne des modifications faites et défaites au hasard, en vérifiant 1 à chaque pas."""
import argparse, concurrent.futures, glob, hashlib, json, os, random, re, shutil, subprocess, sys, tempfile, time
ICI = os.path.dirname(os.path.abspath(__file__)); R = os.path.dirname(os.path.dirname(ICI))
L, I, F = "bas/src/lib.rs", "bas/src/interne.rs", "bas/src/formes.rs"
# nom -> [(fichier, avant, après)] ; `None` : ajouté à la fin
CAS = {
 "corps privé":                 [(L, "    x + 1\n}", "    x + 5\n}")],
 "corps privé, ligne en plus":  [(L, "fn prive(x: i32) -> i32 {\n", "fn prive(x: i32) -> i32 {\n    let x = x + 3;\n")],
 "corps public":                [(L, "    prive(x) * 2", "    prive(x) * 4")],
 "corps public, fin de fichier": [(I, "    0\n}", "    let zero = 0;\n    zero\n}")],
 "fermeture ajoutée, corps privé": [(L, "    x + 1\n}", "    (|y: i32| y + 6)(x)\n}")],
 "nouvelle instance générique":  [(L, "    v.len()\n}", "    let w: std::collections::BTreeMap<u32, String> = v.iter().map(|x| (*x, x.to_string())).collect();\n    w.len()\n}")],
 "instance générique retirée":   [(L, "    let v: Vec<u32> = (0..n).collect();\n    v.len()\n", "    n as usize\n")],
 "corps générique":              [(L, 'format!("<{x:?}>")', 'format!("[{x:?}]")')],
 "fermeture d'un générique":     [(L, "(*x).into() * 2)", "(*x).into() * 3)")],
 "constante d'un corps générique": [(L, "const FACTEUR: i32 = 5;", "const FACTEUR: i32 = 6;")],
 "corps #[inline]":              [(L, "v[i] + 10", "v[i] + 11")],
 "const":                        [(L, "TAILLE: usize = 3", "TAILLE: usize = 4")],
 "const fn":                     [(L, "n * 2 + 1", "n * 2 + 2")],
 "statique":                     [(L, "[1, 2, 3];", "[1, 2, 4];")],
 "statique &str":                [(L, '"bas";', '"tout en bas";')],
 "statique paresseuse":          [(L, "m.to_uppercase()", "m.repeat(2)")],
 "fichier inclus":               [("bas/src/texte.txt", "texte inclus", "autre texte")],
 "impl ajouté":                  [(F, None, "\nimpl Decrit for Carre {\n    fn decrit(&self) -> String {\n        \"à lui\".to_string()\n    }\n}\n")],
 "impl Drop d'un type privé":    [(I, None, "\nimpl Drop for Garde {\n    fn drop(&mut self) {\n        println!(\"fin de {}\", self.0);\n    }\n}\n")],
 "impl dans un corps privé":     [(L, "    x + 1\n}", "    impl crate::Decrit for Carre {\n        fn decrit(&self) -> String {\n            \"caché\".to_string()\n        }\n    }\n    x + 1\n}")],
 "type d'un champ privé":        [(I, "pub b: u32,", "pub b: u64,"), (F, "secret: Secret { a: 2, b }", "secret: Secret { a: 2, b: b.into() }"), (F, "+ self.secret.b\n", "+ self.secret.b as u32\n")],
 "champ privé renommé":          [(I, "pub b: u32,", "pub c: u32,"), (F, "a: 2, b }", "a: 2, c: b }"), (F, "+ self.secret.b\n", "+ self.secret.c\n")],
 "impl Trait : même type":       [(L, "|x| x * 3", "|x| x * 4")],
 "impl Trait : autre type":      [(L, "(0..4).map(|x| x * 3)", "(0..4).map(|x| x * 3).filter(|x| x % 2 == 0)")],
 "fermeture renvoyée":           [(L, "move |x| x + k", "move |x| x - k")],
 "async fn publique":            [(L, "    a + 1\n", "    let b = [a; 5];\n    pas(1).await + b[2]\n")],
 "async fn appelée par une publique": [(L, "std::future::ready(x * 2)", "std::future::ready(x * 3)")],
 "async fn cachée":              [(L, "std::future::ready(x - 1)", "std::future::ready(x - 2)")],
 "macro exportée":               [(L, "$crate::aide($e) * 2", "$crate::aide($e) * 3")],
 "ligne avant un générique":     [(L, "/// Sa ligne se voit dans une panique.\n", "/// Sa ligne se voit dans une panique.\n/// Une de plus.\n")],
 "ligne en tête de fichier":     [(L, "use std::fmt::Debug;\n", "\nuse std::fmt::Debug;\n")],
 "même nombre de lignes, colonnes décalées": [(L, "/// Sa ligne se voit dans une panique.\npub fn generique<T: Debug>(x: T, panique: bool) -> String {", "/// Sa ligne.\npub fn generique<T: Debug>(x: T, panique: bool) -> String  {")],
 "ligne coupée à longueur égale": [(L, "    let s = format!(\"<{x:?}>\");\n    if panique {", "    let s = format!(\"<{x:?}>\");  \n  if panique {")],
 "documentation":                [(L, "/// Sa ligne se voit dans une panique.", "/// Sa ligne est visible dans la panique.")],
 "attribut #[track_caller]":     [(L, "pub fn ou()", "#[track_caller] pub fn ou()")],
 "attribut #[must_use]":         [(L, "pub fn aide(", "#[must_use] pub fn aide(")],
 "attribut #[repr]":             [(F, "#[derive(Debug, Clone, PartialEq, Default)]\npub struct Boite", "#[derive(Debug, Clone, PartialEq, Default)] #[repr(align(32))]\npub struct Boite")],
 "attribut #[inline]":           [(L, "pub fn appelle_prive", "#[inline] pub fn appelle_prive")],
 "variante d'enum":              [(F, "    Vert,\n}", "    Vert,\n    Bleu,\n}"), ("haut/src/lib.rs", 'Couleur::Vert => "vert",', '_ => "vert",')],
 "variante d'enum non traitée":  [(F, "    Vert,\n}", "    Vert,\n    Bleu,\n}")],
 "alias de type":                [(F, "Mesure = f32", "Mesure = f64")],
 "méthode par défaut":           [(F, '"forme".to_string()', '"une forme".to_string()')],
 "constante associée":           [(F, "const COTES: usize = 4;", "const COTES: usize = 5;")],
 "méthode de trait ajoutée":     [(F, "pub trait Forme {\n", "pub trait Forme {\n    fn avant(&self) {}\n")],
 "signature":                    [(L, "pub fn appelle_prive(x: i32) -> i32 {\n    prive(x)", "pub fn appelle_prive(x: impl Into<i32>) -> i32 {\n    prive(x.into())")],
 "fonction supprimée":           [(L, "#[doc(hidden)]\npub fn aide(x: i32) -> i32 {\n    x\n}\n", "")],
 "module privé rendu public":    [(L, "mod interne;", "pub mod interne;")],
 "dépendance ajoutée":           [("bas/Cargo.toml", "[dependencies]\n", '[dependencies]\nextra = { path = "../extra" }\n'), (L, "    x + 1\n}", "    x + extra::supplement()\n}")],
 "fonctionnalité":               [("prog/Cargo.toml", "features = []", 'features = ["grand"]')],
 "auxiliaire de macro procédurale": [("outil/src/lib.rs", "{ 41 }", "{ 50 }")],
 "global_asm!":                  [(L, None, '\nstd::arch::global_asm!(".globl symbole_a_nous", "symbole_a_nous: ret");\n')],
 "global_asm! puis corps":       [(L, None, '\n#[allow(dead_code)]\nfn sous() {}\nstd::arch::global_asm!("/* {} */", sym sous);\n')],
 "erreur dans un corps privé":   [(L, "    x + 1\n}", "    x + \"1\"\n}")],
 "import privé ajouté":         [(L, "use std::fmt::Debug;\n", "use std::fmt::Debug;\n#[allow(unused_imports)]\nuse std::collections::HashSet;\n")],
 "fonction privée ajoutée":     [(L, "    x + 1\n}", "    x + ajoutee()\n}\nfn ajoutee() -> i32 {\n    8\n}")],
 "constante privée ajoutée":    [(L, "    x + 1\n}", "    x + AJOUTEE\n}\nconst AJOUTEE: i32 = 9;")],
 "signature privée":            [(L, "fn prive(x: i32) -> i32 {", "fn prive(x: i32, _y: u8) -> i32 {"), (L, "prive(x) * 2", "prive(x, 1) * 2")],
 "méthode privée ajoutée":      [(F, "    pub fn somme(&self) -> u32 {\n", "    fn autre(&self) -> u32 {\n        5\n    }\n    pub fn somme(&self) -> u32 {\n        self.autre() +\n")],
 "méthode privée homonyme d'une méthode de trait": [(F, "    pub fn somme(&self) -> u32 {\n", "    #[allow(dead_code)]\n    fn nom(&self) -> String {\n        \"privée\".to_string()\n    }\n    pub fn somme(&self) -> u32 {\n")],
 "struct privée ajoutée":       [(I, "pub fn journal(_: &str) -> usize {\n", "#[derive(Debug)]\npub struct Interne2(u8);\npub fn journal(_: &str) -> usize {\n    let _ = format!(\"{:?}\", Interne2(1));\n")],
 "fonction publique ajoutée":   [(L, None, "\npub fn ajoutee_publique() -> i32 {\n    1\n}\n")],
 "fonction privée qui en cache une publique": [(L, None, "\n#[allow(dead_code)]\nfn couleur(n: u32) -> Couleur {\n    formes::couleur(n + 1)\n}\n")],
 "fonction privée appelée par un générique, corps": [(L, "    x - 100\n", "    x - 200\n")],
 "fonction privée appelée par un générique, signature": [(L, "fn auxiliaire(x: i32)", "fn auxiliaire(_y: u8, x: i32)"), (L, "auxiliaire(x.into())", "auxiliaire(0, x.into())")],
 "deux fermetures, deux fichiers": [(I, "    0\n}", "    (|| 0)()\n}"), (L, "    x + 1\n}", "    (|y: i32| y + 6)(x)\n}")],
 "cachée : rendue publique":   [(L, "fn masquee()", "pub fn masquee()")],
 "cachée : corps":              [(L, "    61\n", "    62\n")],
 "cachée : signature":          [(L, "masquee() -> i32 {\n    6", "masquee() -> i32 where u8: Copy {\n    6")],
 "cachée : appelée par un générique": [(L, "    x.into() - 7\n", "    x.into() - masquee()\n")],
 "cachée : constante publique": [(L, "const MASQUE:", "pub const MASQUE:")],
 "cachée : constante":          [(L, "MASQUE: i32 = 81", "MASQUE: i32 = 82")],
 "cachée : méthode publique":   [(L, "fn masque(&self)", "pub fn masque(&self)")],
 "cachée : méthode, corps":     [(L, "        71\n", "        72\n")],
 "crate du milieu, corps":       [("milieu/src/lib.rs", "bas::multiplie(2i16)", "bas::multiplie(3i16)")],
 "avertissement changé":         [("milieu/src/lib.rs", "let inutile = 3;", "let superflu = 3;")],
}
# Ce qui se passe entre la modification et le build comparé : + ou - une modification, un build (arguments), ou un build tué après t secondes.
ETAPES = {
 'montrée puis changée : fonction': ['+cachée : rendue publique', '', '+cachée : corps'],
 'montrée puis cachée : fonction': ['+cachée : rendue publique', '', '-cachée : rendue publique'],
 'changée puis montrée : fonction': ['+cachée : corps', '', '+cachée : rendue publique'],
 'montrée, cachée, montrée : fonction': ['+cachée : rendue publique', '', '-cachée : rendue publique', '', '+cachée : rendue publique'],
 'montrée, cachée, changée, montrée : fonction': ['+cachée : rendue publique', '', '-cachée : rendue publique', '', '+cachée : corps', '', '+cachée : rendue publique'],
 'montrée, bas seule, changée : fonction': ['+cachée : rendue publique', '-p bas', '+cachée : corps', '-p bas'],
 'montrée puis changée : générique': ['+cachée : appelée par un générique', '', '+cachée : corps'],
 'montrée puis cachée : générique': ['+cachée : appelée par un générique', '', '-cachée : appelée par un générique'],
 'changée puis montrée : générique': ['+cachée : corps', '', '+cachée : appelée par un générique'],
 'montrée, cachée, montrée : générique': ['+cachée : appelée par un générique', '', '-cachée : appelée par un générique', '', '+cachée : appelée par un générique'],
 'montrée, cachée, changée, montrée : générique': ['+cachée : appelée par un générique', '', '-cachée : appelée par un générique', '', '+cachée : corps', '', '+cachée : appelée par un générique'],
 'montrée, bas seule, changée : générique': ['+cachée : appelée par un générique', '-p bas', '+cachée : corps', '-p bas'],
 'montrée puis changée : constante': ['+cachée : constante publique', '', '+cachée : constante'],
 'montrée puis cachée : constante': ['+cachée : constante publique', '', '-cachée : constante publique'],
 'changée puis montrée : constante': ['+cachée : constante', '', '+cachée : constante publique'],
 'montrée, cachée, montrée : constante': ['+cachée : constante publique', '', '-cachée : constante publique', '', '+cachée : constante publique'],
 'montrée, cachée, changée, montrée : constante': ['+cachée : constante publique', '', '-cachée : constante publique', '', '+cachée : constante', '', '+cachée : constante publique'],
 'montrée, bas seule, changée : constante': ['+cachée : constante publique', '-p bas', '+cachée : constante', '-p bas'],
 'montrée puis changée : méthode': ['+cachée : méthode publique', '', '+cachée : méthode, corps'],
 'montrée puis cachée : méthode': ['+cachée : méthode publique', '', '-cachée : méthode publique'],
 'changée puis montrée : méthode': ['+cachée : méthode, corps', '', '+cachée : méthode publique'],
 'montrée, cachée, montrée : méthode': ['+cachée : méthode publique', '', '-cachée : méthode publique', '', '+cachée : méthode publique'],
 'montrée, cachée, changée, montrée : méthode': ['+cachée : méthode publique', '', '-cachée : méthode publique', '', '+cachée : méthode, corps', '', '+cachée : méthode publique'],
 'montrée, bas seule, changée : méthode': ['+cachée : méthode publique', '-p bas', '+cachée : méthode, corps', '-p bas'],
 'montrée puis changée : fonction, signature': ['+cachée : rendue publique', '', '+cachée : signature'],
 'montrée puis cachée : fonction, signature': ['+cachée : rendue publique', '', '-cachée : rendue publique'],
 'changée puis montrée : fonction, signature': ['+cachée : signature', '', '+cachée : rendue publique'],
 'montrée, cachée, montrée : fonction, signature': ['+cachée : rendue publique', '', '-cachée : rendue publique', '', '+cachée : rendue publique'],
 'montrée, cachée, changée, montrée : fonction, signature': ['+cachée : rendue publique', '', '-cachée : rendue publique', '', '+cachée : signature', '', '+cachée : rendue publique'],
 'montrée, bas seule, changée : fonction, signature': ['+cachée : rendue publique', '-p bas', '+cachée : signature', '-p bas'],
 'montrée puis changée : générique, signature': ['+cachée : appelée par un générique', '', '+cachée : signature'],
 'montrée puis cachée : générique, signature': ['+cachée : appelée par un générique', '', '-cachée : appelée par un générique'],
 'changée puis montrée : générique, signature': ['+cachée : signature', '', '+cachée : appelée par un générique'],
 'montrée, cachée, montrée : générique, signature': ['+cachée : appelée par un générique', '', '-cachée : appelée par un générique', '', '+cachée : appelée par un générique'],
 'montrée, cachée, changée, montrée : générique, signature': ['+cachée : appelée par un générique', '', '-cachée : appelée par un générique', '', '+cachée : signature', '', '+cachée : appelée par un générique'],
 'montrée, bas seule, changée : générique, signature': ['+cachée : appelée par un générique', '-p bas', '+cachée : signature', '-p bas'],
 'montrée des deux façons': ['+cachée : rendue publique', '', '+cachée : appelée par un générique'],
 "montrée des deux façons, puis d'une": ['+cachée : rendue publique', '+cachée : appelée par un générique', '', '-cachée : rendue publique'],
 "montrée des deux façons, puis d'une, puis changée": ['+cachée : rendue publique', '+cachée : appelée par un générique', '', '-cachée : rendue publique', '', '+cachée : corps'],
 "en deux temps : corps privé":      ["+corps privé", "-p bas"],
 "en deux temps : corps générique":  ["+corps générique", "-p bas"],
 "en deux temps : const":            ["+const", "-p bas"],
 "en trois temps : ligne":           ["+ligne avant un générique", "-p bas", "-p milieu"],
 "en trois temps : corps privé":     ["+corps privé", "-p bas", "-p haut"],
 "en trois temps : impl":            ["+impl ajouté", "-p bas", "-p milieu"],
 "erreur corrigée":                  ["+erreur dans un corps privé", "", "-erreur dans un corps privé", "+corps privé"],
 "erreur et const, puis correction": ["+erreur dans un corps privé", "+const", "", "-erreur dans un corps privé"],
 "erreur, const, retour":            ["+erreur dans un corps privé", "+const", "", "-erreur dans un corps privé", "-const", "+corps public"],
 "erreur en aval, corps privé":      ["+variante d'enum non traitée", "", "-variante d'enum non traitée", "+corps privé"],
 "tué tôt : corps générique":        ["+corps générique", 0.15],
 "tué : corps générique":            ["+corps générique", 0.4],
 "tué : const":                      ["+const", 0.6],
 "tué tard : ligne":                 ["+ligne en tête de fichier", 0.9],
 "tué deux fois":                    ["+async fn publique", 0.3, "+corps privé", 0.5],
 "sans suivi, puis retour":         ["+const", "@0", "", "-const", "@1"],
 "sans suivi, puis retour, générique": ["+corps générique", "@0", "", "-corps générique", "@1"],
 "suivi, sans suivi, suivi":         ["+corps privé", "", "@0", "+corps générique", "", "@1", "+corps public"],
 "aller-retour":                     ["+corps générique", "", "-corps générique", "", "+corps générique"],
 "aller-retour, instance":           ["+instance générique retirée", "", "-instance générique retirée", "", "+corps privé"],
}
a = argparse.ArgumentParser(); a.add_argument("chaine"); a.add_argument("-j", type=int, default=3); a.add_argument("-k", default="")
a.add_argument("--release", action="store_true"); a.add_argument("--hasard", type=int); a.add_argument("--graine", type=int, default=1)
a.add_argument("--garde", action="store_true"); a.add_argument("--sans", action="store_true", help="sans sauter de crate : le nombre d'avant")
o = a.parse_args(); T = f"{R}/tc/{o.chaine}/bin"
ENV = {k: v for k, v in os.environ.items() if not k.startswith(("CARGO", "RUST"))}
JOURNAL = tempfile.mktemp(prefix="raccord-coupure-", dir=R + "/target")  # rustc compare chaque programme corrigé à celui de l'éditeur de liens, et on compte
ENV.update(CARGO_MAGASIN=os.environ.get("CARGO_MAGASIN", "0"), CARGO_BUILD_RUSTC_WRAPPER="", RUSTC=f"{T}/rustc", CARGO_NET_OFFLINE="true", CARGO_TERM_COLOR="never", RUSTFLAGS="-Clinker-features=-lld", CARGO_BUILD_JOBS="4")
PROFIL = ["--release"] if o.release else []
SORTIE = "release" if o.release else "debug"

class Espace:
    def __init__(s, nom):
        s.d = tempfile.mkdtemp(prefix="coupure-", dir=R + "/target"); s.w = s.d + "/w"; shutil.copytree(ICI + "/modele", s.w); s.nom = nom; s.saute = True
    def lit(s, f): return open(f"{s.w}/{f}").read()
    def ecrit(s, f, t): open(f"{s.w}/{f}", "w").write(t)
    def modifie(s, edits, sens=1):
        for f, x, y in edits if sens > 0 else reversed(edits):
            t = s.lit(f)
            if x is None: t = t + y if sens > 0 else t.replace(y, "", 1)
            else:
                x, y = (x, y) if sens > 0 else (y, x)
                if y == "" or x == "":  # une suppression ne se défait pas par remplacement
                    t = s.orig[f] if sens < 0 else t.replace(x, y, 1)
                else:
                    assert t.count(x) >= 1, (s.nom, f, x); t = t.replace(x, y, 1)
            s.ecrit(f, t)
    def propre(s, t): return re.sub(r"thread '(.*?)' \(\d+\)", r"thread '\1'", t.replace(s.w, "/W"))
    def cargo(s, cible, quoi="build", saute=True, plus=(), tue=None, dates=False):
        env = dict(ENV, CARGO_TARGET_DIR=f"{s.d}/{cible}", RUSTC_RACCORD_CHECK="1", CARGO_RACCORD_LOG=JOURNAL, **({"CARGO_CONTENT": "0"} if dates else {}), **({} if saute and s.saute and not o.sans else {"CARGO_SPARE_UNITS": "0"}))
        t = time.monotonic(); cmd = [f"{T}/cargo", quoi, "--message-format=json", *PROFIL, *plus]
        if tue is not None:
            p = subprocess.Popen(cmd, cwd=s.w, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
            try: p.wait(tue)
            except subprocess.TimeoutExpired: os.killpg(p.pid, 9); p.wait()
            return
        r = subprocess.run(cmd, cwd=s.w, env=env, capture_output=True, text=True)
        if "raccord: " in r.stdout + r.stderr: raise Exception("RACCORD FAUX\n" + "\n".join(re.findall(r"raccord: [^\"]{0,900}", r.stdout + r.stderr)[:1]))
        dt = time.monotonic() - t; faites, mess = [], []
        for l in r.stdout.splitlines():
            m = json.loads(l)
            if m["reason"] == "compiler-artifact" and not m["fresh"]: faites.append(m["target"]["name"])
            if m["reason"] == "compiler-message": mess.append(s.propre(m["message"]["rendered"]))
        if "internal compiler error" in r.stderr + r.stdout or "panicked at" in r.stderr: t = r.stderr + "".join(mess); open(f"/tmp/ice-coupure-{os.getpid()}-{time.time():.0f}.txt", "w").write(t); i = max(t.find("panicked at") - 300, 0); raise Exception("ICE\n" + t[i:i + 3000])
        return dict(code=r.returncode, faites=sorted(faites), mess=sorted(mess), dt=dt, err=r.stderr)
    def lance(s, cible):
        r = subprocess.run([f"{s.d}/{cible}/{SORTIE}/prog"], cwd=s.w, capture_output=True, text=True, env={"RUST_BACKTRACE": "0"})
        return s.propre(f"code {r.returncode}\n{r.stdout}\n=== err\n{r.stderr}")
    def objets(s, cible):
        """crate -> chemin de chaque rlib -> empreinte de ses fichiers objets"""
        d = f"{s.d}/{cible}/{SORTIE}"; res = {}
        for f in glob.glob(d + "/**/deps/lib*.rlib", recursive=True) + glob.glob(d + "/build/**/lib*.rlib", recursive=True):
            if "/incremental/" not in f:
                b = open(f, "rb").read(); i = 8; h = {}; longs = b""
                while i < len(b):
                    n, t = b[i:i+16].decode().strip(), int(b[i+48:i+58]); c = b[i+60:i+60+t]; i += 60 + t + t % 2
                    if n == "//": longs = c; continue
                    if n[0] == "/" and n[1:].isdigit(): n = longs[int(n[1:]):].split(b"/\n")[0].decode()
                    if n.endswith(".o"): h[n.split(".")[1]] = hashlib.md5(c).hexdigest()  # l'unité de codegen, sans le suffixe tiré à chaque session
                assert h, f; res.setdefault(os.path.basename(f)[3:].rsplit("-", 1)[0], {})[f] = h
        return res
    def compare(s, etape):
        """le build incrémental de `inc` contre un build à froid, pour `build` et `check`"""
        inc = s.cargo("inc"); froid = s.cargo("froid", saute=False); pb = []
        if inc["code"] != froid["code"]: pb.append(f"{etape} : code {inc['code']} au lieu de {froid['code']}\n{inc['err'][-1500:]}")
        if inc["mess"] != froid["mess"]: pb.append(f"{etape} : messages différents\n--- incrémental\n{''.join(inc['mess'])}\n--- à froid\n{''.join(froid['mess'])}")
        x = None
        if inc["code"] == 0 == froid["code"]:
            x, y = s.lance("inc"), s.lance("froid")
            if x != y: pb.append(f"{etape} : le programme diffère\n" + "\n".join(f"  {p}\n  {q}  <- à froid" for p, q in zip(x.splitlines(), y.splitlines()) if p != q))
        ci = s.cargo("inc-check", "check"); cf = s.cargo("froid-check", "check", saute=False)
        if (ci["code"], ci["mess"]) != (cf["code"], cf["mess"]): pb.append(f"{etape} : `check` diffère\n--- incrémental\n{''.join(ci['mess'])}\n--- à froid\n{''.join(cf['mess'])}")
        for c in ("froid", "froid-check"): shutil.rmtree(f"{s.d}/{c}", ignore_errors=True)
        return inc, ci, x, pb

def cas(nom):
    s = Espace(nom); etapes = ETAPES.get(nom); edits = CAS[nom] if not etapes else []; pb = []
    try:
        s.orig = {f: s.lit(f) for f in (L, I, F, "bas/Cargo.toml")}
        r = s.cargo("inc"); assert r["code"] == 0, r["err"] + "".join(r["mess"]); depart = s.lance("inc"); s.cargo("inc-check", "check")
        s.modifie(edits)
        for e in etapes or ():
            if isinstance(e, float): s.cargo("inc", tue=e); s.cargo("inc-check", "check", tue=e / 2)
            elif e[:1] == "@": s.saute = e == "@1"
            elif e[:1] in ("+", "-") and e[1:] in CAS: s.modifie(CAS[e[1:]], 1 if e[0] == "+" else -1)
            else: s.cargo("inc", plus=e.split()); s.cargo("inc-check", "check", plus=e.split())
        inc, ci, sortie, p = s.compare("modifiée"); pb += p
        if inc["code"] == 0:
            vide = s.cargo("inc")
            if vide["faites"]: pb.append(f"un build de plus recompile {vide['faites']}")
            avant = s.objets("inc"); sautees = [c for c in ("milieu", "haut") if c not in inc["faites"]]
            for c in sautees: os.utime(f"{s.w}/{c}/src/lib.rs")
            if sautees:
                force = s.cargo("inc", dates=True); apres = s.objets("inc")
                if not set(sautees) <= set(force["faites"]): pb.append(f"{sautees} n'ont pas été recompilées de force : {force['faites']}")
                for c in sautees:
                    if avant[c] != apres[c]: pb.append(f"{c} a été sautée à tort : {[n for f in apres[c] for n in apres[c][f] if avant[c].get(f, {}).get(n) != apres[c][f][n]]}")
        for f in glob.glob(ICI + "/modele/**", recursive=True):
            g = s.w + f[len(ICI + "/modele"):]
            if os.path.isfile(f) and open(f).read() != open(g).read(): shutil.copyfile(f, g)
        r = s.cargo("inc")
        if r["code"] != 0: pb.append("défaite : ne se compile plus\n" + r["err"][-1500:])
        elif s.lance("inc") != depart: pb.append("défaite : le programme n'est plus celui du début")
        change = "" if sortie is None else ("sortie changée" if sortie != depart else "même sortie")
        return nom, inc, ci, change, pb
    except Exception as e:
        return nom, dict(faites=[], dt=0), dict(faites=[]), "", pb + [f"{type(e).__name__} : {e}"]
    finally:
        if not o.garde: shutil.rmtree(s.d, ignore_errors=True)

def hasard(graine):
    g = random.Random(graine); s = Espace(f"hasard {graine}"); faits, pb, n, saut = [], [], 0, 0
    noms = [k for k, v in CAS.items() if (o.k in k or g.random() < .15) and all(x and y for _, x, y in v) and "erreur" not in k and "non traitée" not in k]
    try:
        s.orig = {}; s.cargo("inc"); s.cargo("inc-check", "check")
        for pas in range(o.hasard):
            for _ in range(g.choice((1, 1, 2, 3))):
                nom = g.choice(noms); sens = -1 if nom in faits else 1
                if all(s.lit(f).count(x if sens > 0 else y) >= 1 for f, x, y in CAS[nom]):
                    garde = {f: s.lit(f) for f, _, _ in CAS[nom]}
                    try: s.modifie(CAS[nom], sens); (faits.append if sens > 0 else faits.remove)(nom)
                    except AssertionError: [s.ecrit(f, t) for f, t in garde.items()]
            inc, ci, _, p = s.compare(f"pas {pas} {faits}"); pb += p; n += 1; saut += sum(c not in inc["faites"] for c in ("milieu", "haut"))
            if p: break
        return s.nom, n, saut, pb
    except Exception as e: return s.nom, n, saut, pb + [f"{type(e).__name__} : {e}"]
    finally:
        if not o.garde: shutil.rmtree(s.d, ignore_errors=True)

mauvais = 0
with concurrent.futures.ThreadPoolExecutor(o.j) as ex:
    if o.hasard:
        for nom, n, saut, pb in ex.map(hasard, range(o.graine, o.graine + o.j)):
            print(f"{nom} : {n} pas, {saut} crates sautées sur {2*n}", "OK" if not pb else "\n".join(["ÉCHEC", *pb]), flush=True); mauvais += bool(pb)
    else:
        noms = [n for n in [*CAS, *ETAPES] if o.k in n]
        print(f"{'modification':44} {'build : crates recompilées':42} check"); tot = 0
        for nom, inc, ci, change, pb in ex.map(cas, noms):
            tot += len(inc["faites"])
            print(f"{nom:44} {len(inc['faites'])} {' '.join(inc['faites']):40} {len(ci['faites'])} {' '.join(ci['faites']):34} {change}", flush=True)
            for p in pb: print("   ÉCHEC", p.replace("\n", "\n      ")[:2500], flush=True)
            mauvais += bool(pb)
        print(f"{len(noms)} cas, {tot} crates recompilées, {mauvais} en échec")
if os.path.exists(JOURNAL): j = open(JOURNAL).read(); os.remove(JOURNAL); print("raccord : {} programmes corrigés, {} reliés en entier, {} comparés".format(*(len(re.findall(rf"^[^\n]*\t{x}\t", j, re.M)) for x in ("patched", "linked", "same"))))
sys.exit(bool(mauvais))
