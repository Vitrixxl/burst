# trace temporaire : qui fait refaire quoi (QUI_ROUGE=<fichier>)
p="compiler/rustc_middle/src/dep_graph/graph.rs"; s=open(p).read()
i=s.index("    fn try_mark_previous_green<'tcx>("); t=s[i:]
q='''{
                    if let Some(f) = std::env::var_os("QUI_ROUGE") {
                        use std::io::Write;
                        let l = format!("ROUGE {:?} <- {:?}\\n", self.previous.index_to_node(prev_dep_node_index), self.previous.index_to_node(parent_dep_node_index));
                        let _ = std::fs::OpenOptions::new().append(true).create(true).open(f).and_then(|mut f| f.write_all(l.as_bytes()));
                    }
                    return None;
                }'''
s=s[:i]+t.replace("                DepNodeColor::Red => return None,","                DepNodeColor::Red => "+q,2); open(p,"w").write(s)
