#!/bin/sh
# iOS screen-capture pod (local podman, see ios/AGENTS.md).
#   ./ios/pod.sh            build the image and (re)start the pod
#   ./ios/pod.sh shot [f]   save the current screen to f (default ios.png)
#   ./ios/pod.sh tap X Y [ms]                touch (screenshot pixels, 1170x2532)
#   ./ios/pod.sh swipe X1 Y1 X2 Y2 [ms]      drag
#   ./ios/pod.sh get NAME                    copy a route recorded in the web remote to ios/routes/
#   ./ios/pod.sh play NAME [FIRST [LAST]]    play ios/routes/NAME.route
#   ./ios/pod.sh logs|stop
cd "$(dirname "$0")" || exit 2
B=http://127.0.0.1:8090
case "${1:-up}" in
  up)
    podman build -q -t localhost/triglav-ios:latest . >/dev/null || exit 1
    podman kube play --replace kube.yaml >/dev/null || exit 1
    podman pod ps --filter name=triglav-ios --format '{{.Name}} {{.Status}}'
    ;;
  shot)
    out=${2:-ios.png}
    case $out in /*) ;; *) out="$OLDPWD/$out" ;; esac
    curl -sfo "$out" --max-time 60 "$B/screen.png" || { echo "shot failed (./ios/pod.sh logs)" >&2; exit 1; }
    echo "$out"
    ;;
  tap) curl -sf --max-time 60 "$B/tap?x=$2&y=$3&ms=${4:-50}" >/dev/null || { echo "tap failed (./ios/pod.sh logs)" >&2; exit 1; } ;;
  swipe) curl -sf --max-time 60 "$B/swipe?x1=$2&y1=$3&x2=$4&y2=$5&ms=${6:-300}" >/dev/null || { echo "swipe failed (./ios/pod.sh logs)" >&2; exit 1; } ;;
  get)
    [ -n "$2" ] || { echo "usage: $0 get NAME" >&2; exit 2; }
    mkdir -p routes && curl -sfo "routes/$2.route" "$B/routes/$2.route" || { echo "no route $2" >&2; exit 1; }
    echo "ios/routes/$2.route"; cd .. && python3 -m ios.route show "ios/routes/$2.route"
    ;;
  play) shift; name=$1; shift; cd .. && exec python3 -m ios.route play "ios/routes/$name.route" "$@" ;;
  logs) podman logs --tail "${2:-50}" triglav-ios-screen ;;
  stop) podman kube down kube.yaml ;;
  *) sed -n '2,9p' "$0" >&2; exit 2 ;;
esac
