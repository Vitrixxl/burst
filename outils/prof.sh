#!/bin/bash
# prof.sh <chaîne> <modif> <fils> [n] : self-profile de la grosse crate après une modification
cd ~/.cache/rustc-rapide; export CARGO_MAGASIN=0 RUSTC_JOBS_FRONTEND=$3; d=$(mktemp -d /tmp/claude-1000/sp-XXXX); MESURE_DRAPEAUX="-Zself-profile=$d -Zself-profile-events=default" python3 minc2.py $1 build -n 1 -t m-$1 $2 2>&1 | tail -1 | cut -c1-150; f=$(ls -t $d/*.mm_profdata | head -1); ./summarize summarize ${f%.mm_profdata} 2>/dev/null | head -$((${4:-30}+3)) | tail -n +4 | sed 's/ \.\.*//' | cut -c1-110; rm -rf $d
