"""qui.py <perf.data> <note.tsv> [reg|local|hote|tout] : part de chaque sorte de crate, puis coût inclus de chaque requête et étape"""
import collections,re,sys
from charge import charge
S=charge(sys.argv[1]); N={}
for l in open(sys.argv[2]):
    p,n,t,c,h,s=l.rstrip("\n").split("\t"); N[int(p)]=(n,t,"local" if c=="local" else h,s)
tot=sum(s[0] for s in S); K=collections.Counter(); X=collections.Counter(); veut=sys.argv[3] if len(sys.argv)>3 else "tout"; n=int(sys.argv[4]) if len(sys.argv)>4 else 70
Q=re.compile(r"query_impl::(\w+)::|rustc_query_impl::(\w+)::"); E=[(a,re.compile(b)) for a,b in [
("expansion","expand_crate|MacroExpander"),("  dont macros procédurales","rustc_expand::proc_macro|proc_macro::bridge"),("analyse syntaxique","rustc_parse::"),("noms","rustc_resolve::"),("abaissement HIR","rustc_ast_lowering"),("passes précoces de lint","rustc_lint::early"),
("codegen (tout)","codegen_crate|rustc_codegen"),("cranelift+direct","rustc_codegen_cranelift"),("  direct","direct::DirectCompiler"),("  cranelift pur","cranelift_codegen::"),("LLVM","rustc_codegen_llvm|libLLVM"),("  débogage","cranelift::debuginfo"),
("collecte mono","rustc_monomorphize"),("métadonnées écrites","rmeta::encoder"),("métadonnées lues","rmeta::decoder"),("édition de liens rustc","back::link"),("const eval","rustc_const_eval"),("typeck corps","rustc_hir_typeck"),("borrowck","rustc_borrowck"),("  nll régions/typeck","rustc_borrowck::(type_check|region_infer|nll)"),
("passes MIR","rustc_mir_transform"),("construction MIR/THIR","rustc_mir_build"),("  exhaustivité","check_match|rustc_pattern_analysis"),("coherence","rustc_hir_analysis::coherence|coherent_trait|specialization_graph"),("wfcheck","check::wfcheck"),("sélection de traits","rustc_trait_selection|rustc_infer"),("symboles","rustc_symbol_mangling"),("lints tardifs","rustc_lint::late|LateContext"),("rustc_passes","rustc_passes"),("layout","rustc_ty_utils::layout"),("dep_graph (inclus)","DepGraph|dep_graph::graph"),("empreintes","StableHash|HashStable|SipHasher128"),
("éditeur dynamique","ld-linux|_dl_"),("sortie","drop_glue|drop_in_place|exit"),("malloc","_rjem|^malloc$|^free$|^realloc$|^calloc$|__rust_(alloc|dealloc|realloc)"),]]
base=0; I=collections.Counter(); J=collections.Counter(); F=collections.Counter()
for w,comm,pid,dso,pile in S:
    r=N.get(pid); k=r[2] if r else ("autre: "+comm); K[k]+=w; 
    if r: X[(r[0],r[2])]+=w
    if (veut=="tout" and r) or (r and r[2]==veut) or (veut=="reg" and r and r[2] in("cible","hote")):
        base+=w; v=set()
        for x in pile:
            for m in Q.finditer(x): v.add(m[1] or m[2])
        for q in v: I[q]+=w
        t="\n".join(pile)+"\n"+dso
        for a,b in E:
            if b.search(t): J[a]+=w
        if pile: F[pile[0]]+=w
print(f"{tot/1e9:.0f} G ;", " ; ".join(f"{a} {100*b/tot:.1f} %" for a,b in K.most_common(9)))
print("crates :", ", ".join(f"{a[0]}[{a[1][0]}] {100*b/tot:.1f}" for a,b in X.most_common(45)))
print(f"== étapes, % de « {veut} » ({100*base/tot:.1f} % du total)"); print(" ; ".join(f"{a.strip()} {100*J[a]/base:.1f}" for a,_ in E))
print("== requêtes, coût inclus"); print(" ; ".join(f"{a} {100*b/base:.1f}" for a,b in I.most_common(n)))
