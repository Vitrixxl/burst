#!/bin/bash
# semis-vieux.sh <cargo> : chez le voisin, un fichier lu par un script est remplacé par un plus ancien, sans rebuild ; puis un worktree neuf a le même fichier
cd ~/.cache/rustc-rapide; R=$PWD; C=$(realpath $1); W=$(mktemp -d $R/target/vieux-XXXX); trap 'rm -rf $W' EXIT; export CARGO_HOME=$W/ch CARGO_NET_OFFLINE=true RUSTC=$R/tc/uni-v9/bin/rustc CARGO_BUILD_RUSTC_WRAPPER=$W/direct CARGO_MAGASIN=0 CARGO_TERM_COLOR=never GIT_CONFIG_GLOBAL=/dev/null GIT_AUTHOR_NAME=x GIT_AUTHOR_EMAIL=x GIT_COMMITTER_NAME=x GIT_COMMITTER_EMAIL=x
mkdir -p $W/ch $W/a/src; printf '#!/bin/sh\nexec "$@"\n' > $W/direct; chmod +x $W/direct; cd $W/a
printf '[package]\nname = "essai"\nversion = "0.1.0"\nedition = "2021"\n[workspace]\n' > Cargo.toml; echo 'fn main() { println!("{}", include_str!(concat!(env!("OUT_DIR"), "/g.txt"))) }' > src/main.rs; echo target > .gitignore; echo avant > d.txt
echo 'fn main() { println!("cargo:rerun-if-changed=d.txt"); std::fs::copy("d.txt", format!("{}/g.txt", std::env::var("OUT_DIR").unwrap())).unwrap(); }' > build.rs
$C generate-lockfile; git init -q .; git add -A; git commit -qm x; $C build -q; echo "voisin : $(target/debug/essai)"
echo apres > d.txt; touch -d 2020-01-01 d.txt; git commit -qam y; git worktree add -q --detach $W/b; cd $W/b; $C build -q; echo "worktree neuf : source $(cat d.txt), programme $(target/debug/essai)"
