#!/bin/bash
# one test: bash run.sh <name>   (each test has its own ports and its own saved data)
H=$(cd "$(dirname "$0")" && pwd); cd "$H"; N=$1
export NODE_PATH=${NODE_PATH:-$(dirname "$(ls -d $HOME/.npm/_npx/e41f203b7505f1fb/node_modules/playwright | head -1)")}
case $N in
 t1_overview) B=20510; A=shop;; t2_api) B=20520; A=shop;; t3_map) B=20530; A=shop;; t4_runs) B=20540; A=shop;;
 t5_big) B=20550; A=big;; t6_look) B=20560; A="shop big";; t7_empty) B=20570; A=shop;; t8_compare) B=20500; A="shop big";; t9_small) B=20580; A=small;; *) echo "unknown test"; exit 2;; esac
rm -f "out/$N.json"
. ./up.sh $B $N "$A"
if [ "$A" != big ] && [ "$A" != small ] && [ $N != t7_empty ]; then bash traffic.sh http://127.0.0.1:$SHOP > $OH_RUN/with.txt; bash traffic.sh http://127.0.0.1:$SHOP_PLAIN > $OH_RUN/without.txt; fi
case "$A" in *big*) for r in grid deep wide big-answer bulk/r3; do curl -s 127.0.0.1:$BIG/$r > $OH_RUN/big-with-${r/\//-}; curl -s 127.0.0.1:$BIG_PLAIN/$r > $OH_RUN/big-without-${r/\//-}; done;; esac
node $N.js; C=$?; [ -f out/$N.json ] || { echo "[{\"check\":\"$N ran to the end\",\"expected\":\"yes\",\"actual\":\"script stopped, code $C\",\"status\":\"fail\"}]" > out/$N.json; }
exit $C
