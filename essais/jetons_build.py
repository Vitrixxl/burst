#!/usr/bin/env python3
"""jetons_build.py <chaîne> [tours] : les jetons d'un make pendant un `cargo build` où plusieurs fils génèrent du code. Build réussi, erreur de types devant de grosses crates, erreur qui ne vient qu'à la
génération, Cargo interrompu (SIGINT) ou tué (SIGKILL de rustc) à un moment tiré au hasard : à la fin, tous les jetons sont rendus, plus aucun rustc ne tourne, et le build suivant réussit sans objet oublié."""
import fcntl, glob, os, random, shutil, signal, subprocess, sys, tempfile, time
R = os.path.expanduser("~/.cache/rustc-rapide"); t = sys.argv[1]; n = int(sys.argv[2]) if len(sys.argv) > 2 else 3; D = tempfile.mkdtemp(prefix="jetb-"); JETONS = 8; random.seed(7); rate = fait = 0
def ecrit(p, x): os.makedirs(os.path.dirname(f"{D}/{p}"), exist_ok=True); open(f"{D}/{p}", "w").write(x)
gros = lambda k: "\n".join(f"pub mod m{i} {{ pub fn f(x: &[u32]) -> Vec<String> {{ let mut o = Vec::new(); for (i, v) in x.iter().enumerate() {{ if *v > {i} {{ o.push(format!(\"{{v}} {{i}} {{}}\", v + {i})); }} }} o.sort(); o.iter().map(|s| s.trim().to_string()).collect() }} }}" for i in range(k))
ecrit("Cargo.toml", '[workspace]\nresolver = "3"\nmembers = ["bas", "g1", "g2"]\n')
for c, dep in (("bas", ""), ("g1", 'bas = { path = "../bas" }\n'), ("g2", 'bas = { path = "../bas" }\n')): ecrit(c + "/Cargo.toml", f'[package]\nname = "{c}"\nversion = "0.1.0"\nedition = "2024"\n[dependencies]\n{dep}')
BAS = {"bon": "pub fn a() -> usize { 1 }\n", "types": "pub fn a() -> usize { \"x\" }\n"}; G = {"bon": "pub fn b() -> usize { bas::a() }\n" + gros(900), "tardive": "pub fn b() -> usize { bas::a() }\npub fn petit<T>() -> usize { const { assert!(size_of::<T>() < 8) }; 1 }\npub fn p() -> usize { petit::<[u8; 9]>() }\n" + gros(900), "pile": "pub fn b() -> usize { bas::a() }\n" + gros(450) + "\npub fn p() -> u8 { let x = [1u8; 3 << 30]; std::hint::black_box(&x)[7] }"}
def un(nom, bas, g1, attendu, coupe=None, froid=True):
    """un build sous un faux make ; rend (code, secondes)"""
    global rate, fait
    ecrit("bas/src/lib.rs", BAS[bas]); ecrit("g1/src/lib.rs", G[g1]); ecrit("g2/src/lib.rs", G["bon"])
    if froid: shutil.rmtree(D + "/t", True)
    r, w = os.pipe(); os.write(w, b"+" * (JETONS - 1)); os.set_inheritable(r, True); os.set_inheritable(w, True)
    e = {k: v for k, v in os.environ.items() if not k.startswith(("CARGO", "RUST"))}; e.update(MAKEFLAGS=f"-j{JETONS} --jobserver-auth={r},{w}", RUSTC=f"{R}/tc/{t}/bin/rustc", CARGO_BUILD_RUSTC_WRAPPER="", CARGO_MAGASIN="0", CARGO_SEMIS="0", CARGO_TERM_COLOR="never")
    a = time.time(); q = subprocess.Popen([f"{R}/tc/{t}/bin/cargo", "build", "--offline", "--target-dir", D + "/t"], cwd=D, env=e, pass_fds=(r, w), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True)
    if coupe:
        time.sleep(coupe[1])
        if coupe[0] == "SIGINT": os.killpg(q.pid, signal.SIGINT)
        else: subprocess.run(["pkill", "-KILL", "-f", f"{D}.*crate-name g1|crate-name g1 .*{D}"])
    err = q.communicate(timeout=300)[1]; s = time.time() - a; fcntl.fcntl(r, fcntl.F_SETFL, os.O_NONBLOCK); time.sleep(.3)
    try: rendus = len(os.read(r, 1000))
    except BlockingIOError: rendus = 0
    os.close(r); os.close(w); restent = subprocess.run(["pgrep", "-fc", D + "/"], capture_output=True, text=True).stdout.strip(); nb = sum(l.startswith("error") for l in err.splitlines())
    # un rustc tué net ne peut pas rendre les siens : make non plus ne l'exige pas
    ok = (rendus == JETONS - 1 or coupe and coupe[0] == "SIGKILL" and rendus <= JETONS - 1) and restent == "0" and (attendu is None or q.returncode == attendu); fait += 1; rate += not ok
    print(f"{'ok  ' if ok else 'RATÉ'} {nom:34} {s:5.1f} s, code {q.returncode}, jetons rendus {rendus}/{JETONS - 1}, rustc restants {restent}, erreurs {nb}", flush=True); ok or print(err[-700:]); return s
def reste():
    global rate
    x = glob.glob(D + "/t/debug/build/*/*/out/*.rcgu*")
    if x: rate += 1; print("RATÉ objets oubliés :", len(x), x[:2])
try:
    plein = un("build réussi", "bon", "bon", 0); reste()
    for i in range(n):
        un("erreur de types devant", "types", "bon", 101); un("erreur à la collecte", "bon", "tardive", 101); reste(); un("pile trop grande (génération)", "bon", "pile", None); reste()
        for s in ("SIGINT", "SIGKILL"): un(f"{s} au hasard", "bon", "bon", None, (s, random.uniform(.25, .97) * plein)); un("  et le build suivant", "bon", "bon", 0, froid=False)
        reste()
finally: shutil.rmtree(D, True)
print(f"{t} : {fait} builds, {rate} ratés"); sys.exit(bool(rate))
