"""unites.py <noms…> : combien d'unités chaque passage de LLVM refait, et la plus longue"""
import sys
from chemin import *
for nom in sys.argv[1:]:
    projet = next(p for p in DEPS if nom.endswith(p)); print(nom)
    for l in open(f"{W}/res/{nom}.jsonl"):
        x = json.loads(l); f = f"{W}/res/{nom}-{x['etape']}.tsv"
        if x["etape"] == "-" or not os.path.exists(f): continue
        by = lire(f); o = []
        for r in x["rustc"]:
            E = by.get(r["pid"], []); n = len({e[4] for e in E if e[3] == "codegen_module"}); op = sorted((e[1] - e[0] for e in E if e[3] == "LLVM_module_optimize"), reverse=True); lt = [e for e in E if e[3] == "codegen_module_perform_lto"]; re = sorted((e[1] - e[0] for e in E if e[3] == "LLVM_lto_optimize"), reverse=True); T = sorted((e[1] - e[0] for e in lt), reverse=True); co = len([e for e in E if e[3] == "codegen_copy_artifacts_from_incr_cache"])
            if r["mur"] > .5 and E: o.append(f"{r['nom'][:16]} IR {n}, 1er {len(op)} (max {op[0] if op else 0:.1f}), 2e {len(re)}/{len(lt)} (max {T[0] if T else 0:.1f}){f', copies {co}' if co else ''}")
        print(f"   {x['etape']:9} {x['mur']:6.1f} s | " + " ; ".join(o))
