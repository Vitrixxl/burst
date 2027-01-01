"""compare.py <a> <b> [projets…] : deux séries de mesure.py, commit par commit : secondes, CPU, instructions, RAM de la plus grosse crate"""
import json,os,sys
a,b=sys.argv[1:3]; W=os.path.dirname(os.path.abspath(__file__)); S=[0,0]
for p in sys.argv[3:] or json.load(open(W+"/projets.json")):
    f=[f"{W}/res/{x}-{p}.jsonl" for x in(a,b)]
    if not all(map(os.path.exists,f)): continue
    A,B=[{x["etape"]:x for x in map(json.loads,open(g))} for g in f]; K=[k for k in A if k in B and k!="-"]; t=lambda D,c: sum(D[k][c] for k in K); r=lambda D: max((x["ram"] for k in K for x in D[k]["rustc"]),default=0); d=lambda c: f"{t(A,c):7.1f} -> {t(B,c):7.1f} ({100*(t(B,c)/t(A,c)-1):+5.1f} %)"
    if not K: continue
    S[0]+=t(A,"mur"); S[1]+=t(B,"mur"); print(f"{p:10} {len(K):2} commits : attente {d('mur')} s, CPU {d('cpu')} s, {d('g')} G, plus gros rustc {r(A)} -> {r(B)} Mo ; à froid {A['-']['mur']:.1f} -> {B['-']['mur']:.1f} s, {A['-']['g']:.0f} -> {B['-']['g']:.0f} G")
    if "-v" in os.environ.get("V",""): [print(f"     {k:10} {A[k]['mur']:6.2f} -> {B[k]['mur']:6.2f}") for k in K]
if S[0]: print(f"en tout {S[0]:.0f} -> {S[1]:.0f} s ({100*(S[1]/S[0]-1):+.1f} %)")
