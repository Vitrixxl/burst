"""habitudes.py : dans les sessions passées, ce qui précède chaque commande cargo : structure, corps seuls ou rien. Seulement des totaux, aucun contenu. Approché : les modifications faites par
le shell sont jugées d'après le texte de la commande."""
# Entre deux commandes cargo : les modifications de .rs touchent-elles la structure (éléments, imports, attributs) ou seulement des corps ? Totaux seulement.
import json,glob,os,re,collections
cargo=re.compile(r'(?:^|[;&|(\s])cargo\s+(?:\+\S+\s+)?(check|build|run|test|clippy)\b')
elem=re.compile(r'^\s*(?:pub(?:\([^)]*\))?\s+)?(?:(?:async|const|unsafe|extern(?:\s+"[^"]*")?|default)\s+)*(fn|struct|enum|union|trait|impl|use|mod|static|const|type|macro_rules!|extern\s+crate)\b.*')
attr=re.compile(r'^\s*#!?\[.*')
sh=re.compile(r'(sed -i|perl -i|> *\S+\.rs|write\(|git (checkout|stash|merge|pull|rebase|cherry-pick|apply)|patch |cargo fmt|rustfmt)')
def tetes(s): return collections.Counter(re.sub(r'\s+',' ',m.group(0).split('{')[0]).strip() for l in s.splitlines() if (m:=elem.match(l) or attr.match(l)))
champs=re.compile(r'^\s*(?:pub(?:\([^)]*\))?\s+)?[a-z_]\w*\s*:\s*[A-Z&\[(][^=;]*,\s*$')
T=collections.Counter(); N=collections.Counter(); Q=collections.Counter(); Z=collections.Counter()
for f in glob.glob(os.path.expanduser('~/.claude/projects/*/*.jsonl')):
    if 'rustc-rapide' in f: continue
    st=collections.defaultdict(lambda:[0,0,0,None])  # corps, structure, inconnu, dernière commande
    for l in open(f,errors='ignore'):
        if '"tool_use"' not in l: continue
        try: d=json.loads(l)
        except ValueError: continue
        c=(d.get('message') or {}).get('content'); cwd=d.get('cwd','')
        if not isinstance(c,list): continue
        for x in c:
            if x.get('type')!='tool_use': continue
            i=x['input']; s=st[cwd]
            if x['name'] in('Edit','MultiEdit') and str(i.get('file_path','')).endswith('.rs'):
                for e in i.get('edits') or [i]:
                    a,b=str(e.get('old_string','')),str(e.get('new_string',''))
                    if tetes(a)!=tetes(b) or sum(map(bool,map(champs.match,a.splitlines())))!=sum(map(bool,map(champs.match,b.splitlines()))): s[1]+=1; T['éditions structure']+=1
                    else: s[0]+=1; T['éditions corps']+=1
            elif x['name']=='Write' and str(i.get('file_path','')).endswith('.rs'): s[1]+=1; T['fichiers écrits']+=1
            elif x['name']=='Bash':
                cmd=str(i.get('command','')); m=cargo.findall(cmd)
                if sh.search(cmd) and '.rs' in cmd:
                    t=re.sub(r"(\"\"\"|'''|r\"|r'|\\n|\(\"|\('|,\s*\"|,\s*'|^[+-])","\n",cmd,flags=re.M); h=tetes(t)
                    if 'git ' in cmd and re.search(r'git (checkout|stash|merge|pull|rebase|cherry-pick|apply)',cmd) or 'cat >' in cmd and '.rs' in cmd: s[1]+=1
                    elif any(n%2 for n in h.values()): s[1]+=1
                    elif 'replace' in cmd or 'sed -i' in cmd or 'perl' in cmd: s[0]+=1
                    else: s[2]+=1
                if m:
                    k2=(s[3] or '-')+' → '+m[0]; s[3]=m[-1]; k='rien' if not any(s[:3]) else 'structure' if s[1] else 'inconnu (shell)' if s[2] else 'corps seuls'
                    N[k]+=1
                    if k=='rien' and s[3]: Z[k2]+=1
                    if k in('corps seuls','structure'): Q[(k,min(s[0]+s[1],6))]+=1
                    s[0]=s[1]=s[2]=0
print(T); print('ce qui précède une commande cargo :',N.most_common()); print(sorted(Q.items()))

print('sans rien changer entre les deux :',Z.most_common(16))
