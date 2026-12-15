#!/bin/sh
# Web page on the device (android/web.py; deploy first): buzzer, brightness, logs, start/stop/abort,
# screenshot.
#   ./android/web.sh          (re)start it in the background, then print its URL
#   ./android/web.sh stop     stop it
#   ./android/web.sh status   say whether it is running
# ./android/run.sh restarts it after every deploy. It does not survive a reboot of the device.
HOST=root@192.168.1.200
D=/data/data/com.termux/files/home/triglav
PORT=8080
dev() { timeout 20 ssh -o BatchMode=yes $HOST "$1" < /dev/null 2>/dev/null; }
pid() { dev "p=\$(cat $D/web.pid 2>/dev/null) && grep -q android.web /proc/\$p/cmdline 2>/dev/null && echo \$p"; }
P=$(pid)
case "$1" in
  "")
    [ -n "$P" ] && dev "kill $P" && sleep 1
    dev "nohup sh $D/android/bin/tg android.web $PORT < /dev/null > $D/web.out 2>&1 &"
    sleep 2
    [ -n "$(pid)" ] || { echo "web: failed to start (see $D/web.out)" >&2; exit 1; }
    echo "http://${HOST#*@}:$PORT/"
    ;;
  stop) [ -n "$P" ] && dev "kill $P"; echo "stopped" ;;
  status) [ -n "$P" ] && echo "running: http://${HOST#*@}:$PORT/" || echo "not running" ;;
  *) sed -n '2,7p' "$0"; exit 2 ;;
esac
