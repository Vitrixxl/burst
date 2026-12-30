#!/bin/bash
# perf-fleet.sh <chaîne> <modif> : perf sur le rustc de la grosse crate après une modification ; /tmp/perf-fleet.data
cd ~/.cache/rustc-rapide; W=$PWD/logs/perf-w.sh; c=$(python3 -c "import re;print(re.search(r'cible = .*\"(\w+)\"\)',open('enrobe.py').read())[1])")
printf '#!/bin/bash\ncase " $* " in *" --crate-name %s "*) exec taskset -c 0-7 %s/perf record -q -e cpu_core/cycles/u -F 5000 -o /tmp/perf-fleet.data env -u LD_LIBRARY_PATH "$@";; esac; exec "$@"\n' $c $PWD > $W; chmod +x $W
sed "s|R + \"/enrobe.py\"|\"$W\"|; s|^R = .*|R = \"$PWD\"|" minc2.py > /tmp/minc-perf.py; MESURE_BIDON=1 python3 /tmp/minc-perf.py $1 build -n 1 -t m-$1 $2 2>&1 | tail -1
