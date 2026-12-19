# source it: starts the fake service and the apps, each with and without openhood. $1 = first port, $2 = data name, $3 = which apps
B=${1:-20500}; D=${2:-dev}; APPS=${3:-"shop big"}
H=$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" && pwd); PY=$H/../venv/bin/python
R=$H/tmp/$D; rm -rf "$R"; mkdir -p "$R/data"
export UPSTREAM_LOG=$R/upstream.log UPSTREAM=http://127.0.0.1:$((B+9)) OPENHOOD_DATA=$R/data PYTHONDONTWRITEBYTECODE=1
touch $UPSTREAM_LOG; PIDS=""
$PY $H/apps/upstream.py $((B+9)) & PIDS="$PIDS $!"
export OH_RUN=$R SHOP=$((B)) SHOP_DASH=$((B+1)) SHOP_PLAIN=$((B+2)) BIG=$((B+3)) BIG_DASH=$((B+4)) BIG_PLAIN=$((B+5))
go(){ (cd $H/apps/$1 && TRACE=$R/trace-$2.log WITH_OPENHOOD=$3 DASH_PORT=$4 exec $PY -m uvicorn main:app --host 127.0.0.1 --port $5 >$R/$2.log 2>&1) & PIDS="$PIDS $!"; }
case "$APPS" in *shop*) go shop shop 1 $SHOP_DASH $SHOP; go shop shop-plain 0 0 $SHOP_PLAIN;; esac
case "$APPS" in *big*) go big big 1 $BIG_DASH $BIG; go big big-plain 0 0 $BIG_PLAIN;; esac
down(){ kill $PIDS 2>/dev/null; }
trap down EXIT
# other programs on this machine can use up the local ports for a moment: wait until some are free
for i in $(seq 60); do [ $(netstat -an | grep -c TIME_WAIT) -lt 9000 ] && break; sleep 1; done
PORTS=""
case "$APPS" in *shop*) PORTS="$SHOP $SHOP_DASH $SHOP_PLAIN";; esac
case "$APPS" in *big*) PORTS="$PORTS $BIG $BIG_DASH $BIG_PLAIN";; esac
case "$APPS" in *small*) go small small 1 $SHOP_DASH $SHOP; PORTS="$SHOP $SHOP_DASH";; esac
for p in $PORTS; do
 for i in $(seq 100); do curl -s -o /dev/null http://127.0.0.1:$p/ && break; sleep .2; done; done

sleep ${WARM:-7} # the first calls after a start are saved without functions (see t0_startup.py): wait for that to pass
