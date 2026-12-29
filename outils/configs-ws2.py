import json
L="-Clinker-features=-lld"
def t(n,**e): return {"env":{"RUSTC":f"$R/tc/{n}/bin/rustc","RUSTFLAGS":L,**e},"cargo":f"$R/tc/{n}/bin/cargo"}
c={"base":{"env":{"RUSTC":"$R/tc/base/bin/rustc","LD_LIBRARY_PATH":"$R/tc/base/lib"},"cargo":"$R/tc/base/bin/cargo"},
 "off":t("1.100.1"),"h1":t("h1",RUSTC_BOOTSTRAP="1"),
 "h1-j8":t("h1",RUSTC_BOOTSTRAP="1",RUSTFLAGS=L+" -Zunstable-options --jobs-frontend=8"),
 "h1-tard":t("h1",RUSTC_BOOTSTRAP="1",RUSTFLAGS=L+" -Zearly-metadata=no")}
for n in ("h2","h3","h4","h5","final"): c[n]=t(n); c[n+"-j1"]=t(n,RUSTC_JOBS_FRONTEND="1"); c[n+"-llvm"]=t(n,RUSTC_DEV_BACKEND="llvm")
json.dump(c,open("configs.json","w"),indent=1)
