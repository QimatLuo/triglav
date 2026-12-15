#!/bin/sh
# Control the buzzer on the device from this computer (android/buzzer.py; deploy first).
#   ./android/buzzer.sh 30        set the volume to 30 (0-100; it sounds after a farm exits)
#   ./android/buzzer.sh status    show the current volume and frequency
#   ./android/buzzer.sh hz 2000   set the frequency (100-5000 Hz, default 1000)
#   ./android/buzzer.sh beep [S]  sound it for S seconds (default 1) at the current volume
#   ./android/buzzer.sh [quiet]   silence it (otherwise it sounds until the next farm starts)
# Volume and frequency also change a sounding buzzer (within 1 s).
HOST=root@192.168.1.200
D=/data/data/com.termux/files/home/triglav
bz() { ssh $HOST "sh $D/android/bin/tg android.buzzer $*" < /dev/null 2>/dev/null; }
usage() { sed -n '2,8p' "$0"; exit 2; }
case "$1" in
  ""|quiet) bz off ;;
  status) echo "volume $(bz volume), $(bz hz) Hz" ;;
  hz) case "$2" in *[!0-9]*) usage ;; esac; echo "$(bz hz $2) Hz" ;;
  beep) case "${2:-1}" in *[!0-9.]*) usage ;; esac; bz test "${2:-1}" ;;
  *[!0-9]*) usage ;;
  *) bz volume "$1" ;;
esac
