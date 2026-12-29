#!/usr/bin/env python3
"""graphe.py <dep-graph.bin officiel> <queries.rs> : nombre de nœuds et d'arêtes par type."""
import re, sys, struct, collections
d = open(sys.argv[1], "rb").read()[:-13]; q = open(sys.argv[2]).read()
nq = re.findall(r"^    non_query (\w+)", q, re.M); qs = re.findall(r"^    query (\w+)\(", q, re.M); K = nq + qs
node_max, n, e = struct.unpack("<3Q", d[-24:]); bits = (len(K) - 1).bit_length(); print(len(K), "types,", n, "nœuds,", e, "arêtes,", len(d) >> 20, "Mo")
p = 7 + d[6] + 8; mk = (1 << bits) - 1; N = collections.Counter(); E = collections.Counter(); B = collections.Counter(); u = struct.Struct("<H").unpack_from
for _ in range(n):
    h = u(d, p)[0]; k = h & mk; w = ((h >> bits) & 3) + 1; l = (h >> (bits + 2)) - 1; s = p; p += 38
    if l < 0:
        l = sh = 0
        while True:
            b = d[p]; p += 1; l |= (b & 127) << sh; sh += 7
            if b < 128: break
    p += l * w; N[k] += 1; E[k] += l; B[k] += p - s
for k, c in sorted(N.items(), key=lambda x: -B[x[0]])[:45]: print(f"{K[k]:45} {c:9d} nœuds {E[k]:10d} arêtes ({E[k]/c:6.1f}) {B[k]/1e6:7.1f} Mo")
