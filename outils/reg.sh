#!/bin/bash
# reg.sh <config> <projet> <commande cargo> [fichier modifié] : instructions d'une recompilation après une modification, et le détail par rustc
R=~/.cache/rustc-rapide; cf=$1 p=$2 k=$3; cd $R; [ compte -nt compte.c ] || gcc -O2 -o compte compte.c
python3 - "$cf" "$p" "$k" <<'P'
import json, os, re, subprocess, sys
R=os.path.expanduser("~/.cache/rustc-rapide"); src=open(R+"/bench.py").read().rsplit("main()",1)[0]; exec(src.replace("__file__","'"+R+"/bench.py'"))
cf,p,k=sys.argv[1:]; c=json.load(open(R+"/configs.json"))[cf]; P=PROJ[p]; d=B+"/"+P["dir"]; f=d+"/"+P["edit"]; t=f"{R}/target/reg-{cf}/{p}"
w=R+"/logs/reg-w.sh"; open(w,"w").write(f'#!/bin/bash\nn=?; for ((i=1;i<=$#;i++)); do [ "${{!i}}" = --crate-name ] && j=$((i+1)) && n=${{!j}}; done\n{R}/compte "$@" 2> >(tee >(grep COMPTE | sed "s/^/$n /" >> $REG) | grep -v COMPTE >&2)\n'); os.chmod(w,0o755)
env={**os.environ,"CARGO_NET_OFFLINE":"true","CARGO_TARGET_DIR":t,"REG":R+"/logs/reg.txt",**{a:b.replace("$R",R) for a,b in c.get("env",{}).items()},"CARGO_BUILD_RUSTC_WRAPPER":w}
cmd=[c.get("cargo","cargo").replace("$R",R),*k.split()]
def go(compte):
    open(env["REG"],"w").close(); r=subprocess.run(([R+"/compte"] if compte else [])+cmd,cwd=d,env=env,stderr=subprocess.PIPE,text=True)
    if r.returncode: sys.exit(r.stderr[-1500:])
    return re.findall(r"COMPTE.*",r.stderr)[-1:] , [l.split() for l in open(env["REG"])]
edit(f,1); go(False); edit(f,2); go(False)
a,_=go(True); print(cf,"à vide     ",*a)
edit(f,3); a,L=go(True); edit(f,None); print(cf,"modifié    ",*a)
for l in L: print("    ",l[0].ljust(28),*l[2:4],l[5]+"s")
P
