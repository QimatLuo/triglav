#!/bin/sh
# Set the device screen brightness from this computer.
#   ./android/brightness.sh 10   set the brightness slider to 10% (0-100)
#   ./android/brightness.sh      show the current slider value
# The slider is not linear: low percentages are much darker than they sound.
HOST=root@192.168.1.200
if [ -z "$1" ]; then
  ssh $HOST cmd display get-brightness --unit percentage < /dev/null 2>/dev/null
  exit
fi
case "$1" in *[!0-9.]*) echo "usage: $0 [0-100]" >&2; exit 2 ;; esac
ssh $HOST "cmd display set-brightness $1 --unit percentage && cmd display get-brightness --unit percentage" \
  < /dev/null 2>/dev/null
