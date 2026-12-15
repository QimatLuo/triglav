#!/bin/sh
# Publish the guide (site files + data.json) to the gh-pages branch for GitHub Pages.
#   guide/publish.sh
# The branch holds only the built site and is force-replaced each time; main never contains data.json.
set -e
cd "$(dirname "$0")"
[ -f data.json ] || { echo "data.json missing: run extract.py first (see AGENTS.md)" >&2; exit 1; }
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
cp index.html app.js qa.js style.css data.json "$tmp"/
[ -d img ] && cp -r img "$tmp"/
touch "$tmp"/.nojekyll
printf "User-agent: *\nDisallow: /\n" > "$tmp"/robots.txt
# Cache-busting: Pages lets browsers cache for 10 min; tie every asset URL to this build.
build=$(date +%s)
sed -i "s/\(src\|href\)=\"\(app\.js\|qa\.js\|style\.css\)\"/\1=\"\2?v=$build\"/g; s/<script src=\"qa/<script>window.BUILD='$build'<\/script>\n<script src=\"qa/" "$tmp"/index.html
src=$(git rev-parse --short HEAD)
git -C "$tmp" init -q -b gh-pages
git -C "$tmp" add -A
git -C "$tmp" -c user.name="$(git config user.name)" -c user.email="$(git config user.email)" commit -q -m "guide from $src"
git -C "$tmp" push -q -f "$(git remote get-url origin)" gh-pages
echo "pushed gh-pages (from $src)"
