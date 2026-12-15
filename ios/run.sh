#!/bin/sh
# Run an iOS farm (ios/farms/<farm>) in a container in the triglav-ios pod (./ios/pod.sh first).
#   ./ios/run.sh 1f [ARGS]       foreground; Ctrl+C stops (touch ios/out/<farm>.stop: after this round)
#   ./ios/run.sh MODULE [ARGS]   any module, e.g. ./ios/run.sh triglav.vision.item_info --image ios/out/x.png
# The repo is mounted at /app; files the farm writes (logs, items.log, screenshots) go to ios/out/.
# Only one at a time (container triglav-ios-run); stop a stuck one: podman stop -t 0 triglav-ios-run
cd "$(dirname "$0")/.." || exit 2
[ $# -ge 1 ] || { sed -n '2,5p' "$0" >&2; exit 2; }
m=$1; shift
[ -d "ios/farms/$m" ] && m=ios.farms.$m
mkdir -p ios/out
t=; [ -t 0 ] && t=-it
# Fixed name: a second farm/module driving the phone at the same time fails to start instead.
# --restart no: a container in the pod inherits its restartPolicy Always and would run again and again.
exec podman run --rm --restart no $t --name triglav-ios-run --pod triglav-ios -v "$PWD":/app:z -w /app/ios/out \
  -e PYTHONPATH=/app -e PYTHONDONTWRITEBYTECODE=1 -e PYTHONUNBUFFERED=1 -e TRIGLAV_WANT=ios.want \
  localhost/triglav-ios python -m "$m" "$@"
