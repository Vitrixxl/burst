#!/usr/bin/env python3
"""fils.py <chaîne> <projet> --ou <dossier> [-n 7] : le temps et le CPU de mold selon son nombre de fils, sur les vrais liens d'un projet (capturés puis rejoués), en alternance ; à lancer quand la machine est calme"""
import argparse, glob, os, re, shutil, statistics as st, subprocess, sys
a = argparse.ArgumentParser(); a.add_argument("chaine"); a.add_argument("projet"); a.add_argument("--ou", required=True); a.add_argument("-n", type=int, default=7); a.add_argument("--fils", default="1,2,3,4,6,8,12"); o = a.parse_args()
R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); T = f"{R}/tc/{o.chaine}/bin"; os.makedirs(o.ou + "/traces", exist_ok=True); H = os.path.expanduser("~")
j = o.ou + "/cc"; open(j, "w").write(f'''#!/bin/bash
o=; p=; for a in "$@"; do [ "$p" = -o ] && o=$a; p=$a; done; case "$o" in *build_script*|*.so) exec {H}/.cargo/cc-rapide "$@";; esac
d={o.ou}/traces/$(basename "$o"); mkdir -p "$d"; pwd > "$d/dossier"; : > "$d/args"; i=0
for a in "$@"; do case "$a" in *.rcgu.o|*/symbols.o|*/raw-dylibs) i=$((i+1)); cp -r "$a" "$d/$i-$(basename "$a")" 2>/dev/null && a="$d/$i-$(basename "$a")";; esac; printf '%s\\0' "$a" >> "$d/args"; done
exec {H}/.cargo/cc-rapide "$@"
'''); os.chmod(j, 0o755)
env = {k: v for k, v in os.environ.items() if not k.startswith(("CARGO", "RUST"))}; env.update(RUSTC=f"{T}/rustc", CARGO_BUILD_RUSTC_WRAPPER="", CARGO_NET_OFFLINE="true", CARGO_MAGASIN="0", CARGO_SEMIS="0", CARGO_RACCORD="0", CARGO_BUILD_JOBS="5", RUSTFLAGS="-Clinker-features=-lld", CARGO_TARGET_DIR=o.ou + "/cible", CARGO_TARGET_X86_64_UNKNOWN_LINUX_GNU_LINKER=j)
if not glob.glob(o.ou + "/traces/*"): r = subprocess.run(["taskset", "-c", "0-4", f"{T}/cargo", "build"], cwd=o.projet, env=env, capture_output=True, text=True); assert r.returncode == 0, r.stderr[-2000:]
for t in sorted(glob.glob(o.ou + "/traces/*")):
    args = open(t + "/args").read().split("\0")[:-1]; args[args.index("-o") + 1] = o.ou + "/exe"; r = {}
    for _ in range(o.n):
        for f in map(int, o.fils.split(",")):
            c = subprocess.run([R + "/compte", H + "/.cargo/cc-rapide", *args, f"-Wl,--no-fork,--threads={f}"], cwd=open(t + "/dossier").read().strip(), capture_output=True, text=True).stderr; m = re.search(r"COMPTE ([\d.]+) Gi  mur ([\d.]+) s  cpu ([\d.]+)", c)
            if not m: sys.exit(c[-1500:])
            r.setdefault(f, []).append(tuple(map(float, m.groups())))
    print(f"{os.path.basename(t)} ({os.path.getsize(o.ou + '/exe') / 1e6:.0f} Mo) : " + " | ".join(f"{f} fils {st.median(x[1] for x in v) * 1000:.0f} ms, cpu {st.median(x[2] for x in v) * 1000:.0f} ms, {min(x[0] for x in v):.2f} G" for f, v in r.items()), flush=True)
