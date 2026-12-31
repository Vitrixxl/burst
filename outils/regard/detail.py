"""detail.py <perf.data> <note.tsv> : const eval et collecte par crate, crates compilées deux fois, coût des étapes sur TOUT le build"""
import collections,re,sys
from charge import charge
S=charge(sys.argv[1]); N={}
for l in open(sys.argv[2]):
    p,n,t,c,h,s=l.rstrip("\n").split("\t"); N[int(p)]=(n,t,"local" if c=="local" else h,s)
tot=sum(s[0] for s in S); M={"const eval":r"rustc_const_eval::(interpret|const_eval)","collecte":"rustc_monomorphize","borrowck":"rustc_borrowck","wfcheck":"check::wfcheck","exhaustivité":"check_match|rustc_pattern","typeck corps":"rustc_hir_typeck","passes MIR":"rustc_mir_transform","MIR/THIR":"rustc_mir_build","codegen (backend)":"rustc_codegen_","coherence":"coherence|specialization_graph","lints+passes":"rustc_lint::|rustc_passes|rustc_privacy","expansion":"expand_crate|MacroExpander","noms":"rustc_resolve::","abaissement":"rustc_ast_lowering","métadonnées écrites (propre)":"rmeta::encoder"}
M={a:re.compile(b) for a,b in M.items()}; C=collections.defaultdict(collections.Counter); T=collections.Counter(); PC=collections.Counter(); PX=collections.Counter(); QF=collections.Counter()
D=collections.defaultdict(lambda: collections.Counter())
for w,comm,pid,dso,pile in S:
    r=N.get(pid)
    if not r: continue
    D[r[3]][(pid,r[2])]+=w; t="\n".join(pile)
    # exclusif : l'étape la plus proche de la feuille
    pour=next((a for x in pile for a,b in M.items() if b.search(x)),"?"); PX[(pour,"reg" if r[2]!="local" else "local")]+=w
    for a,b in M.items():
        if b.search(t): C[a][r[0]]+=w; T[a]+=w
print("inclus, % du build :"," ; ".join(f"{a} {100*b/tot:.1f}" for a,b in T.most_common()))
print("exclusif (étape la plus proche), % du build :"," ; ".join(f"{a}[{k}] {100*b/tot:.1f}" for (a,k),b in PX.most_common(30)))
for a in("const eval","collecte"): print(a,":"," ; ".join(f"{x} {100*v/tot:.2f}" for x,v in C[a].most_common(14)))
dup=[(sum(v.values())-max(v.values()),k,len(v)) for k,v in D.items() if len(v)>1 and "registry" in k]
print(f"compilées plusieurs fois : {len(dup)} sources, {100*sum(x[0] for x in dup)/tot:.1f} % du build :"," ; ".join(f"{k.split('/')[-3] if '/src/' in k else k} ×{n} {100*w/tot:.2f}" for w,k,n in sorted(dup,reverse=True)[:16]))
