#!/bin/bash
# colonne.sh <chaîne> : en incrémental, une fonction décalée de 256 colonnes garde-t-elle son ancienne position ?
R=~/.cache/rustc-rapide/tc/$1/bin/rustc; W=$(mktemp -d); trap 'rm -rf "$W"' EXIT; cd $W; faux=0
for p in 10 266 522; do python3 -c "
import sys; p=int(sys.argv[1]); open('e.rs','w').write('fn a()->u32{ 1 }\n/*'+'x'*p+'*/ fn f(v:&[u32],i:usize)->u32{ v[i] }\nfn main(){ let v=vec![1u32]; println!(\"{}\", a()+f(&v,std::env::args().count()+5)); }\n')" $p
  $R --edition 2024 -Cincremental=inc e.rs -o e 2>/dev/null; c=$(./e 2>&1 | grep -o 'e.rs:2:[0-9]*' | cut -d: -f3); [ "$c" = $((p+35)) ] || { echo "décalage $p : colonne $c au lieu de $((p+35))"; faux=1; }; done
[ $faux = 0 ] && echo "$1 : bon"; exit $faux
