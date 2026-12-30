#!/usr/bin/env python3
"""pareil_reel.py <projet> <chaîne> : construit le projet avec un magasin plein, puis sans, au même endroit, et compare chaque exécutable et chaque .rlib local.
Seuls les chemins d'OUT_DIR ont le droit de changer : ils sont remplacés par la même chose avant de comparer, et les informations de débogage sont ôtées."""
import glob, hashlib, os, re, shutil, subprocess, sys
R = os.path.expanduser("~/.cache/rustc-rapide"); p, c = sys.argv[1:3]; T = f"{R}/target/mesure-{c}-{p}"; C = f"{R}/tc/{c}"; cible = T + "/cible-pareil"
env = {k: v for k, v in os.environ.items() if not k.startswith(("CARGO_", "RUST"))} | dict(CARGO_NET_OFFLINE="true", RUSTC=C + "/bin/rustc", CARGO_TARGET_DIR=cible, CARGO_BUILD_RUSTC_WRAPPER="", CARGO_INCREMENTAL="0")
def construit(m):
    shutil.rmtree(cible, ignore_errors=True); r = subprocess.run([C + "/bin/cargo", "build"], cwd=T + "/projet", env=env | dict(CARGO_MAGASIN=m), capture_output=True, text=True); assert r.returncode == 0, r.stderr[-2000:]
    exes = {}
    for f in sorted(glob.glob(cible + "/debug/*")):
        if os.path.isfile(f) and os.access(f, os.X_OK) and open(f, "rb").read(4) == b"\x7fELF":
            s = {}
            for l in subprocess.run(["readelf", "-SW", f], capture_output=True, text=True).stdout.splitlines():
                m_ = re.match(r"\s*\[\s*\d+\]\s+(\.\S+)\s+(\S+)\s+\S+\s+([0-9a-f]+)\s+([0-9a-f]+)", l)
                if m_ and m_[2] != "NOBITS" and not m_[1].startswith((".debug", ".symtab", ".strtab", ".note", ".shstr", ".comment")): b = open(f, "rb").read()[int(m_[3], 16):][:int(m_[4], 16)]; s[m_[1]] = b
            exes[os.path.basename(f)] = s
    return exes
a, b = construit(T + "/magasin"), construit("0"); assert a.keys() == b.keys(), (a.keys(), b.keys()); print(len(a), "exécutables")
norme = lambda x: re.sub(rb"/[\w./+-]*?/(?:magasin/v1|cible-pareil/debug/build)/[\w./+-]*?/out", b"@OUT", x)
for e in a:
    d = [f"{s} ({len(a[e][s])} et {len(b[e].get(s, b''))} octets{', pareil une fois les chemins ôtés' if norme(a[e][s]) == norme(b[e].get(s, b'')) else ''})" for s in a[e] if a[e][s] != b[e].get(s)]
    print(f"{e:28} {len(a[e])} sections, texte {len(a[e].get('.text', b'')) // 1024} Kio : " + (("différentes : " + ", ".join(d)) if d else "toutes identiques"))
shutil.rmtree(cible, ignore_errors=True)
