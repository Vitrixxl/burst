import json,subprocess,os
R={}; os.environ["CARGO_HOME"]=os.path.abspath("cargo-home"); u=lambda n:n.replace("-","_")
for p,s in ((p,c.get("sous",".")) for p,c in json.load(open("projets.json")).items()):
    j=json.loads(subprocess.run([os.path.expanduser("~/.cache/rustc-rapide/tc/1.100.1/bin/cargo"),"metadata","--offline","--no-deps","--format-version=1"],cwd=f"bench/{p}/{s}" if p not in os.environ.get("AILLEURS","") else "/tmp/rc/native",capture_output=True,text=True).stdout)
    lib={x["name"]:next((u(t["name"]) for t in x["targets"] if set(t["kind"])&{"lib","rlib","proc-macro"}),None) for x in j["packages"]}; r=dict(lib={},bin={})
    for x in j["packages"]:
        d=[lib[y["name"]] for y in x["dependencies"] if lib.get(y["name"]) and y["kind"]!="dev"]
        for t in x["targets"]:
            if "bin" in t["kind"]: r["bin"][u(t["name"])]=d+([lib[x["name"]]] if lib[x["name"]] else [])
            elif lib[x["name"]]==u(t["name"]): r["lib"][u(t["name"])]=d
    R[p]=r
json.dump(R,open("deps.json","w")); print(json.dumps(R)[:1500])
