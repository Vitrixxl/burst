#!/usr/bin/env python3
"""lit-uif.py <journaux...> : le bilan des suites lancées par ui-final.sh (compiletest écrit du JSON), et le début de chaque échec"""
import json, re, sys
for f in sys.argv[1:]:
    n = {"ok": 0, "failed": 0, "ignored": 0}; e = []; fin = None
    for l in open(f, errors="replace"):
        if not l.startswith("{"): continue
        try: j = json.loads(l)
        except ValueError: continue
        if j.get("type") == "test" and j.get("event") in n:
            n[j["event"]] += 1
            if j["event"] == "failed": e.append((j["name"], j.get("stdout", "")))
        if j.get("type") == "suite" and j["event"] != "started": fin = j
    print(f"{f.rsplit('-', 1)[-1]} : {n['ok']} passés, {n['failed']} échecs, {n['ignored']} ignorés ; fin de suite : {'oui' if fin else 'NON'}")
    for x, t in e: m = re.search(r"(?m)^(error.*|thread .* panicked.*)$", t); print("  ", x, "|", (m[1] if m else t.strip()[:120])[:150])
