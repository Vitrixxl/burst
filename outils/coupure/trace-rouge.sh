#!/bin/bash
# trace-rouge.sh <modif> : pourquoi chaque requête de fleet est refaite ? (une version temporaire de rustc, faite à partir de l'arbre courant)
cd ~/.cache/rustc-rapide; python3 - <<'E'
import os
p=os.path.expanduser("~/.cache/rustc-rapide/src/rustc-1.100.1-src/compiler/rustc_middle/src/dep_graph/graph.rs"); s=open(p).read()
i=s.index("    fn try_mark_previous_green<'tcx>("); t=s[i:]
q='{ if std::env::var_os("QUI_ROUGE").is_some() { eprintln!("ROUGE {:?} <- {:?}", self.previous.index_to_node(prev_dep_node_index), self.previous.index_to_node(parent_dep_node_index)); } return None }'
s=s[:i]+t.replace("                DepNodeColor::Red => return None,",f"                DepNodeColor::Red => {q}, // TEMPORAIRE",2); open(p,"w").write(s)
E
./x.sh rouge build --stage 1 compiler library -j 14 > logs/rouge.suivi 2>&1; head -1 logs/rouge.suivi; rm -rf tc/rouge; grep -q '^code 0' logs/rouge.suivi && ./fige.sh rouge | tail -1; (cd src/rustc-1.100.1-src && git checkout -q -- compiler/rustc_middle); bash rouge.sh $1
python3 - <<'E'
import re,collections
R=[l.rstrip("\n") for l in open("/tmp/rouge.txt",errors="replace") if l.startswith("ROUGE")]; C=collections.Counter(); V=collections.defaultdict(set)
for l in R:
    a,b=l[6:].split(" <- ",1); k=re.match(r"\w+",a)[0]; m=re.match(r"\w+",b)[0]; C[(k,m)]+=1; V[(k,m)].add((a,b))
for (k,m),n in C.most_common(200):
    if k in ("typeck_root","mir_borrowck","hir_owner","thir_body","items_of_instance","optimized_mir","mir_built","type_of","size_estimate","collect_and_partition_mono_items"): print(n,k,"<-",m,"|",re.sub(r"\b\w+\[\w{4}\]::","",sorted(V[(k,m)])[len(V[(k,m)])//2][0])[:110],"|",re.sub(r"\b\w+\[\w{4}\]::","",sorted(V[(k,m)])[len(V[(k,m)])//2][1])[:90])
E
