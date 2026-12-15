#!/bin/sh
# Deploy this repo to the device ($D) and hand the files to the Termux user.
#   ./android/deploy.sh
# Only code and templates are replaced; logs, items.log and screenshots on the device stay.
# Removed files are not deleted on the device (delete them there by hand).
# Uploads over ssh stdin hang now and then (more likely the bigger they are), so the archive is
# sent in small chunks, each retried, and only extracted once its checksum matches.
HOST=root@192.168.1.200
D=/data/data/com.termux/files/home/triglav
TMP=/data/local/tmp/deploy
CHUNK=32k
cd "$(dirname "$0")/.." || exit 2
L=$(mktemp -d) || exit 2
trap 'rm -rf "$L"' EXIT
tar cf - --exclude=__pycache__ android triglav farms templates | gzip -9 > "$L/a.tgz"
SUM=$(md5sum < "$L/a.tgz" | cut -d' ' -f1)
(cd "$L" && split -b $CHUNK a.tgz part.)
dev() { timeout "$1" ssh -o BatchMode=yes $HOST "$2" 2>/dev/null; }
dev 20 "rm -rf $TMP && mkdir -p $TMP" < /dev/null || { echo "deploy: device not reachable" >&2; exit 1; }
for p in "$L"/part.*; do
  n=0
  until dev 10 "cat > $TMP/${p##*/}" < "$p"; do
    n=$((n + 1))
    [ $n -lt 5 ] || { echo "deploy: upload of ${p##*/} failed" >&2; exit 1; }
  done
done
dev 60 "cd $TMP && cat part.* > a.tgz && [ \$(md5sum < a.tgz | cut -d' ' -f1) = $SUM ] \
  && mkdir -p $D && cd $D && gzip -dc $TMP/a.tgz | tar xf - && chown -R 10127:10127 $D \
  && rm -rf $TMP" < /dev/null || { echo "deploy: extract failed (checksum?)" >&2; exit 1; }
echo "deployed to $D"
