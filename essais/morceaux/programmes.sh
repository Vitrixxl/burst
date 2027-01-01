#!/bin/bash
# programmes.sh <chaîne> : chaque programme de prog/, sans coupe puis coupé de plusieurs façons, avec toutes sortes d'options : même sortie, même code, et deux constructions identiques à l'octet près
W=$HOME/.cache/rustc-rapide/tranches; d=$W/tc/$1; T=$W/programmes-$1; rm -rf $T; mkdir -p $T; cp $W/prog/*.rs $T/; cd $T; faux=0 bons=0
b() { rm -rf cache; RUSTC_MODULE_CACHE=$T/cache RUSTC_SIZE_OF_PARTS=$3 RUSTC_MODULE_CACHE_LOG=$T/journal $d/bin/rustc --edition 2021 $2 -Clinker=$HOME/.cargo/cc-rapide -Clinker-features=-lld $1.rs -o $4 2>&1 | grep -E "^error|panicked|LLVM ERROR" -A5 | head -20; }
l() { ./$1 > $1.s 2> $1.e; echo $? >> $1.s; sed -i -E 's/\([0-9]+\) panicked/panicked/' $1.e; }
while read -r o; do for f in *.rs; do n=${f%.rs}; b $n "$o" 0 $n-0; l $n-0; for s in 1 100 1000; do : > journal; b $n "$o" $s $n-c; b $n "$o" $s $n-d; c=$(grep -c "^cut" journal); cmp -s $n-c $n-d || { echo "PAS PAREIL deux fois : $n $s $o"; faux=$((faux+1)); }; l $n-c; if cmp -s $n-c.s $n-0.s && cmp -s $n-c.e $n-0.e; then bons=$((bons+1)); else echo "FAUX $n $s ($o)"; diff $n-c.s $n-0.s | head -4; faux=$((faux+1)); fi; [ $s = 1 ] && [ $c = 0 ] && echo "RIEN DE COUPÉ : $n ($o)"; done; done; done <<'O'
-O -Ccodegen-units=4
-O -Ccodegen-units=16 -Cdebuginfo=2
-Copt-level=3 -Ccodegen-units=2 -Cdebuginfo=1
-Copt-level=1 -Ccodegen-units=4
-Copt-level=s -Ccodegen-units=4 -Cdebuginfo=2
-Copt-level=z -Ccodegen-units=4
-O -Ccodegen-units=4 -Crelocation-model=static
-O -Ccodegen-units=4 -Ctarget-cpu=native
-O -Ccodegen-units=4 -Cdebug-assertions=on -Coverflow-checks=on
-O -Ccodegen-units=4 -Cforce-frame-pointers=yes -Cstrip=symbols
-O -Ccodegen-units=4 -Csymbol-mangling-version=v0 -Cdebuginfo=2
O
echo "$1 : $bons bons, $faux faux"; rm -rf $T; exit $((faux > 0))
