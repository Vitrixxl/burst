set -e
R=$HOME/.cache/rustc-rapide-inc; cd $R
while ! grep -q prêt setup.log; do sleep 1; done
cp dl/bench.py bench.py; for f in agrege.py bench.py critique.py inc.py fige.sh file.sh juste.sh profinc.sh x.sh src/rustc-1.100.1-src/bootstrap.toml; do sed -i -E 's#rustc-rapide-inc(-inc)*\b#rustc-rapide-inc#g' $f; done
cd src/rustc-1.100.1-src; git fetch -q $R/dl/inc2.bundle incremental:recu; git merge -q --ff-only recu
git log --oneline | head -2; git status --short | grep -v '^??' | head; echo suite prête
cd $R; ./x.sh b0 build --stage 1 compiler library src/tools/cargo -j 11 && ./fige.sh i0
