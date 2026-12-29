#!/bin/bash
# suites.sh : les suites de rustc que ces changements touchent, l'une après l'autre
R=$HOME/.cache/rustc-rapide-inc; cd $R/src/rustc-1.100.1-src
RM=$(ls -d tests/run-make/{artifact-incr*,dep-graph,dirty-incr*,dump-mono-stats,incr*,metadata-stub-incremental-reuse,*reproducible*,unstable-feature-usage-metrics-incremental} | tr '\n' ' ')
cd $R; ./x.sh t-cgu test tests/codegen-units --stage 1 -j 6 --no-fail-fast; ./x.sh t-rm test $RM --stage 1 -j 6 --no-fail-fast; ./x.sh t-ui test tests/ui --stage 1 -j 8 --no-fail-fast; echo FIN
