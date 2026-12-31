"""compare.py <a.data> <a.tsv> <b.data> <b.tsv> : par étape la plus proche de la feuille, G d'instructions dans les crates du registre, avant et après"""
import collections,re,sys
from charge import charge
M=[("const eval",r"rustc_const_eval::(interpret|const_eval)"),("collecte","rustc_monomorphize"),("borrowck","rustc_borrowck"),("wfcheck","check::wfcheck"),("exhaustivité","check_match|rustc_pattern"),("typeck corps","rustc_hir_typeck"),("passes MIR","rustc_mir_transform"),("MIR/THIR","rustc_mir_build"),("codegen","rustc_codegen_|cranelift"),("coherence","coherence|specialization_graph"),("lints+passes","rustc_lint::|rustc_passes|rustc_privacy"),("expansion","rustc_expand|rustc_builtin"),("analyse syntaxique","rustc_parse|rustc_lexer"),("noms","rustc_resolve::"),("abaissement","rustc_ast_lowering"),("métadonnées écrites","rmeta::encoder"),("hir_analysis autre","rustc_hir_analysis"),("ty_utils","rustc_ty_utils"),("symboles","rustc_symbol")]
M=[(a,re.compile(b)) for a,b in M]; T=[]
for f,n in((sys.argv[1],sys.argv[2]),(sys.argv[3],sys.argv[4])):
    N={}
    for l in open(n): p,c,t,k,h,s=l.rstrip("\n").split("\t"); N[int(p)]=(c,k)
    C=collections.Counter(); K=collections.Counter()
    for w,comm,pid,dso,pile in charge(f):
        r=N.get(pid)
        if not r or r[1]!="reg": C["(hors registre)"]+=w; continue
        C[next((a for x in pile for a,b in M if b.search(x)),"?")]+=w; K[r[0]]+=w
    T.append((C,K))
(a,ka),(b,kb)=T
for k in sorted(set(a)|set(b),key=lambda k:-a[k]): print(f"{k:22} {a[k]/1e9:7.1f} {b[k]/1e9:7.1f}  {100*(b[k]/max(a[k],1)-1):+5.0f} %")
print("crates :"," ; ".join(f"{k} {ka[k]/1e9:.1f}→{kb[k]/1e9:.1f}" for k,_ in ka.most_common(30)))
