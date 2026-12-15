#!/bin/sh
# Run a farm on the device in the background (survives closing ssh / shutting down this computer).
# Only one farm can run at a time.
#   ./android/run.sh FARM    start FARM (a directory under farms/, e.g. gl1 or 26f) with nohup, then
#                    follow its log; if it is already running, just follow the log
#   ./android/run.sh         follow the log of the running farm
#   ./android/run.sh stop    the running farm finishes its current round, then exits (creates FARM.stop)
#   ./android/run.sh abort   stop the running farm right away (TERM)
#   ./android/run.sh log [FARM] [N]  show the last N (default 50) lines of FARM's log (default: the running
#                    farm, else the most recently written log); follows it if that farm is running
# Ctrl+C only stops following the log; the farm keeps running. The buzzer: ./android/buzzer.sh.
# Starting a farm also (re)starts the web page (./android/web.sh): http://192.168.1.200:8080/
cd "$(dirname "$0")/.." || exit 2
HOST=root@192.168.1.200
D=/data/data/com.termux/files/home/triglav
FARMS=$(cd farms && for f in */; do [ -f "$f/__main__.py" ] && echo "${f%/}"; done)

usage() { sed -n '2,12p' "$0"; exit 2; }

# Prints the name of the running farm (nothing if none).
running() {
  ssh -o BatchMode=yes $HOST "for f in $(echo $FARMS); do
      p=\$(cat $D/\$f.pid 2>/dev/null) && grep -q farms.\$f /proc/\$p/cmdline 2>/dev/null && echo \$f
    done" < /dev/null 2>/dev/null | head -n 1
}

follow() { exec ssh -t $HOST tail -n "$2" -f $D/$1.log 2>/dev/null; }

R=$(running)
case "$1" in
  "")
    [ -n "$R" ] || { echo "no farm is running"; usage; }
    echo "$R is running; following the log"
    follow "$R" 20
    ;;
  stop)
    [ -n "$R" ] || { echo "no farm is running"; exit 1; }
    ssh $HOST "touch $D/$R.stop" < /dev/null 2>/dev/null
    echo "$R will stop after the current round; following the log"
    follow "$R" 5
    ;;
  log)
    F=${2:-$R}
    N=${3:-50}
    if [ -z "$F" ]; then
      F=$(ssh -o BatchMode=yes $HOST "cd $D && ls -t $(for f in $FARMS; do printf '%s.log ' $f; done) 2>/dev/null | head -n 1" < /dev/null 2>/dev/null)
      F=${F%.log}
      [ -n "$F" ] || { echo "no log found"; exit 1; }
    fi
    echo "$FARMS" | grep -qx -- "$F" || usage
    if [ "$F" = "$R" ]; then
      echo "$F is running; following the log"
      follow "$F" "$N"
    fi
    echo "$F is not running; last $N lines of $F.log"
    ssh $HOST "tail -n $N $D/$F.log" < /dev/null 2>/dev/null
    ;;
  abort)
    [ -n "$R" ] || { echo "no farm is running"; exit 1; }
    # TERM makes the loop drop the current action (the running input command is killed).
    ssh $HOST "kill -TERM \$(cat $D/$R.pid)" < /dev/null 2>/dev/null
    echo "$R interrupted; following the log until it exits"
    follow "$R" 5
    ;;
  *)
    echo "$FARMS" | grep -qx -- "$1" || usage
    if [ "$R" = "$1" ]; then
      echo "$1 is already running; following the log"
    elif [ -n "$R" ]; then
      echo "$R is running; stop it first (./android/run.sh stop or ./android/run.sh abort)"; exit 1
    else
      ./android/deploy.sh || { echo "deploy failed: not starting (try again)"; exit 1; }
      ./android/web.sh > /dev/null || echo "web page failed to start (./android/web.sh)"
      echo "starting $1 in the background"
      ssh $HOST "nohup sh $D/android/bin/tg $1 < /dev/null > /dev/null 2>&1 &" < /dev/null 2>/dev/null
      sleep 1
    fi
    follow "$1" 20
    ;;
esac
