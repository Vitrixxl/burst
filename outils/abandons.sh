#!/bin/bash
# abandons.sh <modif> : construit l'arbre de construction courant avec une trace temporaire (tc/abd), puis dit pourquoi les aides abandonnent sur la grosse crate
cd ~/.cache/rustc-rapide/src/rustc-1.100.1-src; python3 - <<'P'
p='compiler/rustc_data_structures/src/sync/speculation.rs'; s=open(p).read()
if "QUI_ABANDONNE" not in s:
    s=s.replace("#[cold]\n#[inline(never)]\npub fn cancel() -> ! {\n    assert!(is_helper());\n","#[cold]\n#[inline(never)]\n#[track_caller]\npub fn cancel() -> ! {\n    assert!(is_helper());\n    if std::env::var_os(\"QUI_ABANDONNE\").is_some() { let l = std::panic::Location::caller(); eprintln!(\"ABANDON {}:{}\\n{}\\nFINPILE\", l.file(), l.line(), std::backtrace::Backtrace::force_capture()); }\n",1)
    s=s.replace("#[inline]\npub fn no_side_effects() -> bool {","#[inline]\n#[track_caller]\npub fn no_side_effects() -> bool {",1); open(p,'w').write(s)
P
cd ~/.cache/rustc-rapide; ./construit.sh abd > logs/construit-abd.out 2>&1; cat logs/construit-abd.out | tail -3
export CARGO_MAGASIN=0 RUSTC_JOBS_FRONTEND=4; sed 's|^    if r.returncode: ecrit|    open("/tmp/claude-1000/minc-stderr.txt", "w").write(r.stderr)\n&|' minc2.py > minc-e.py; python3 minc-e.py abd build -n 1 -t m-abd const > /dev/null; QUI_ABANDONNE=1 RUSTC_SHOW_HELPER_PANICS=1 python3 minc-e.py abd build -n 1 -t m-abd $1 | tail -1 | cut -c1-100
python3 - <<'P'
import re,collections
t=open("/tmp/claude-1000/minc-stderr.txt",errors="replace").read(); C=collections.Counter()
print("paniques",len(re.findall(r"panicked at",t)),collections.Counter(re.findall(r"panicked at ([^\n]*)",t)).most_common(4))
for x in t.split("ABANDON ")[1:]:
    x=x.split("FINPILE")[0]; q=re.findall(r"query_vtables::(\w+)",x); C[x.split("\n")[0][-50:]+"  "+" < ".join(dict.fromkeys(q))[:240]]+=1
for k,v in C.most_common(16): print(v,k)
P
