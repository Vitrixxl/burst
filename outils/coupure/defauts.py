#!/usr/bin/env python3
"""defauts.py <motif de crate> <commande...> : pendant ses blocages sur une page, quel code de rustc attend, et quels fichiers projetés ne sont pas en mémoire ?"""
import bisect, collections, ctypes, mmap, os, re, subprocess, sys, time
m = re.compile(sys.argv[1]); P = subprocess.Popen(sys.argv[2:]); PC = collections.Counter(); absents = {}; maj = {}
libc = ctypes.CDLL(None, use_errno=True); libc.mmap.restype = ctypes.c_void_p; libc.mmap.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_long]; libc.munmap.argtypes = [ctypes.c_void_p, ctypes.c_size_t]; libc.mincore.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_char_p]
def absent(f):
    try: fd = os.open(f, os.O_RDONLY)
    except OSError: return None
    n = os.fstat(fd).st_size
    if not n: os.close(fd); return 0, 0
    a = libc.mmap(None, n, 1, 1, fd, 0); os.close(fd)
    if a in (None, 2**64 - 1): return None
    v = ctypes.create_string_buffer((n + 4095) // 4096); libc.mincore(a, n, v); libc.munmap(a, n); r = v.raw[:(n + 4095) // 4096]; return sum(not x & 1 for x in r) * 4 // 1024, n >> 20
vus = set()
while P.poll() is None:
    for p in os.listdir("/proc"):
        if not p.isdigit(): continue
        try:
            c = open(f"/proc/{p}/cmdline").read().split("\0")
            if "--crate-name" not in c or not m.search(c[c.index("--crate-name") + 1]) or not c[0].endswith("rustc"): continue
            k = c[c.index("--crate-name") + 1]; s = open(f"/proc/{p}/stat").read().rsplit(")", 1)[1].split(); maj[(k, p)] = int(s[9])
            for t in os.listdir(f"/proc/{p}/task"):
                if open(f"/proc/{p}/task/{t}/stat").read().rsplit(")", 1)[1].split()[0] != "D": continue
                a = open(f"/proc/{p}/task/{t}/syscall").read().split()
                if a[0] != "-1": PC[(k, "appel " + a[0])] += 1; continue
                pc = int(a[2], 16)
                for l in open(f"/proc/{p}/maps"):
                    x, d, o, *_ , f = (l.split(None, 5) + [""])[:6] if len(l.split()) > 5 else (*l.split()[:5], "")
                    b, e = (int(y, 16) for y in x.split("-"))
                    if b <= pc < e: PC[(k, f"{os.path.basename(f.strip())}+{pc - b + int(o, 16):#x}")] += 1; break
                if p not in vus and s[13 - 0]:
                    vus.add(p); T = collections.Counter()
                    for f in {l.split(None, 5)[5].strip() for l in open(f"/proc/{p}/maps") if len(l.split()) > 5 and l.split()[5].startswith("/")}:
                        q = absent(f)
                        if q and q[0]: T[re.sub(r".*/", "", f)] = q
                    absents[(k, p)] = sorted(T.items(), key=lambda x: -x[1][0])[:7]
        except (OSError, IndexError, ValueError): pass
    time.sleep(0.02)
for (k, w), v in PC.most_common(16): print(f"{v:5} fois {k:22} {w}")
for (k, p), l in absents.items(): print(f"{k} : {maj[(k, p)]} défauts majeurs ; hors mémoire (Mo sur Mo) : " + ", ".join(f"{f[:44]} {a}/{b}" for f, (a, b) in l))
