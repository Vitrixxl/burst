import json, os, sys
R = os.path.dirname(os.path.abspath(__file__)); e, *cs = sys.argv[1:]
L = [json.loads(l) for l in open(f"{R}/series/{e}.jsonl")]
print(f"{'projet':7}{'scénario':11}{'config':10}{'temps':>8}{'CPU':>9}{'instr. Gi':>11}{'RAM Mo':>8}   rapport temps / instructions / RAM   (passages propres)")
for p, s in dict.fromkeys((l["projet"], l["scenario"]) for l in L):
    ref = None
    for c in cs:
        X = [l for l in L if (l["projet"], l["scenario"], l["config"]) == (p, s, c)]
        if not X: continue
        Y = [l for l in X if not l["pollue"]] or X; m = [min(l[k] for l in Y) for k in ("mur", "gi", "ram")]; cpu = min(l["cpu"] for l in Y)
        ref = ref or m; r = " / ".join(f"{a/b:4.2f}×" if b else "-" for a, b in zip(ref, m))
        print(f"{p:7}{s:11}{c:10}{m[0]:7.2f}s{cpu:8.1f}s{m[1]:11.1f}{m[2]:8d}   {r}   ({sum(not l['pollue'] for l in X)}/{len(X)})")
