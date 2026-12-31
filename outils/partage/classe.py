#!/usr/bin/env python3
"""classe.py <profil.txt…> : temps propre par requête (un seul fil) rangé par étape"""
import re, sys, collections
E = [("lecture, macros", r"^(parse_|expand_|derive_|maybe_building|configure_|pre_AST|early_lint|AST_valid|complete_gated|maybe_create|std_macro|dropping_ast|inject|metadata_reg|metadata_load|crate_inject|plugin)"),
     ("noms", r"^(resolve_|late_resolve|finalize_|resolver|compute_effective|build_reduced|check_unused|report_|resolutions|index_ast|crate_for_resolver|early_doc)"),
     ("HIR", r"^(lower_to_hir|hir_|opt_hir|local_def|opt_local|source_span|def_span|def_ident|hir_attr|index_hir|hash)"),
     ("graphe et cache", r"^(incr_comp|encode_query|serialize|drop_dep|self_profile|copy_all|persist|setup_dep|finalize_session|garbage|incremental)"),
     ("métadonnées", r"^(generate_crate_metadata|encode_|metadata_encode|exported_|crate_hash|write_crate|metadata_)"),
     ("génération de code", r"(codegen|cgu|LLVM|mono|items_of|symbol|instance|link|object|finish_ongoing|collect_and|assert_symbols|size_estimate|share_generics|module)"),
     ("lints", r"(lint|dead|live_symbols|check_mod_deathness)"),
     ("emprunts, MIR", r"(mir|borrow|optimized|unsafety|promoted|thir|drop|liveness|coroutine|const_|eval_|reachable|constness)"),
     ("types, traits", r"(type|typeck|trait|impl|predicates|generics|fn_sig|well_formed|variance|param_env|adt|coherence|evaluate_obl|normalize|layout|assoc|wf|check_mod|privacy|visib|specializ|fn_abi|inferred|needs_drop|is_copy|is_sized|is_freeze|item_)")]
for f in sys.argv[1:]:
    C = collections.Counter(); D = collections.defaultdict(list); tot = 0
    for l in open(f):
        m = re.match(r"\| (\S.*?) \.* *\| ([\d.]+)(ns|µs|ms|s) ", l)
        if not m: 
            if "Filtered results" in l or "Artifact" in l: break
            continue
        t = float(m[2]) * {"ns": 1e-9, "µs": 1e-6, "ms": 1e-3, "s": 1}[m[3]]; n = m[1].strip(); tot += t
        k = next((k for k, r in E if re.search(r, n)), "divers"); C[k] += t; D[k].append((t, n))
    print(f"== {f.split('/')[-1]} : {tot:.2f} s")
    for k, t in C.most_common(): print(f"   {k:22} {t:5.2f} s  " + ", ".join(f"{n} {x*1000:.0f}" for x, n in sorted(D[k], reverse=True)[:7]))
