#!/bin/bash
# stat.sh <n> <chaînes…> : cycles, instructions et temps, en alternance, sur trois crates du registre ; un fil, un cœur
R=$HOME/.cache/rustc-rapide; cd $R/regard; P=$R/dl/perf/usr; n=$1; shift; O=/dev/shm/regard-s; mkdir -p $O; Z=$R/regard/sources/hub-nu; E=${EV:-cycles:u,instructions:u,L1-icache-load-misses:u,topdown-fe-bound:u,slots:u,branch-misses:u}
c() { case $1 in regex) echo --crate-name regex_syntax --edition=2021 $Z/regex-syntax-0.8.12/src/lib.rs --cfg 'feature="default"' --cfg 'feature="std"' --cfg 'feature="unicode"';; zlib) echo --crate-name zlib_rs --edition=2021 $Z/zlib-rs-0.6.9/src/lib.rs --cfg 'feature="std"' --cfg 'feature="rust-allocator"';; semver) echo --crate-name memchr --edition=2021 $(ls -d $Z/memchr-2*)/src/lib.rs --cfg 'feature="std"' --cfg 'feature="alloc"';; esac; }
for i in $(seq $n); do for p in ${CR:-regex semver}; do for t in "$@"; do d=$R/tc/$t; [ -d $d ] || d=$R/regard/$t
 echo "$p $t $(env LD_LIBRARY_PATH=$P/lib RUSTC_JOBS_FRONTEND=1 nice -n 19 taskset -c 3 $P/bin/perf stat -x, -e $E env -u LD_LIBRARY_PATH $d/bin/rustc $(c $p) --crate-type lib --emit=dep-info,metadata,link -C debuginfo=2 --cap-lints allow --out-dir $O 2>&1 >/dev/null | awk -F, '/:u/{printf "%s=%s ",$3,$1}')"; done; done; done > $O/r
python3 - <<'Y'
import collections,statistics as s
D=collections.defaultdict(lambda: collections.defaultdict(list))
for l in open("/dev/shm/regard-s/r"):
    p,t,*r=l.split()
    for x in r: k,v=x.split("="); D[(p,t)][k].append(int(v))
ref={}
for (p,t),e in D.items():
    m={k:min(v) for k,v in e.items()}; ref.setdefault(p,m); r=ref[p]; print(f"{p:7} {t:12}"," ".join(f"{k[:-2]} {v/1e6:.0f}M ({100*(v/r[k]-1):+.1f}%)" for k,v in m.items()), f"écart {100*(s.median(e['cycles:u'])/m['cycles:u']-1):.1f}%")
Y
rm -rf $O
