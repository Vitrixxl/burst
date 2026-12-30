#!/usr/bin/env python3
"""chaines.py <projet> <chaîne> <crate> : les chaînes C (.rodata.str1.1) des archives construites par les scripts, avec et sans magasin, qui diffèrent."""
import glob, os, re, sys
R = os.path.expanduser("~/.cache/rustc-rapide"); T = f"{R}/target/mesure-{sys.argv[2]}-{sys.argv[1]}/magasin/v1"
for f in glob.glob(T + "/*/*/target/**/*", recursive=True):
    if os.path.isfile(f) and f.endswith((".a", ".o")):
        b = open(f, "rb").read(); s = {x for x in re.findall(rb"[\x20-\x7e]{12,}", b) if b"/magasin/v1/" in x}
        if s: print(os.path.relpath(f, T)[:110], len(s), max(s, key=len)[:170].decode())
