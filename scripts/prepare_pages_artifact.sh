#!/usr/bin/env bash
# Deploy committed bytes only; preserve the existing root content and public paths.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
dest=${1:?Usage: prepare_pages_artifact.sh NEW_OUTPUT_DIRECTORY}
[[ ! -e "$dest" ]] || { echo "Output directory already exists" >&2; exit 1; }
paths=(CNAME README.md Zikaotv-Otedola-Bridge-Tanker-Fire-Updated.zip
  Zikaotv-updated-nafdac-aba-video.zip Zikaotv-updated-wike-fubara-fixed.zip
  archive assets google5fdabf734e208242.html index-7.html index.html
  robots.txt scripts sitemap.xml tests updates)
mkdir -p -- "$dest"
git archive --format=tar HEAD -- "${paths[@]}" | tar -xf - -C "$dest"
[[ "$(tr -d '\r\n' < "$dest/CNAME")" == "zikaotv.com.ng" ]]
[[ -s "$dest/index.html" && -s "$dest/updates/index.html" && -s "$dest/sitemap.xml" ]]
if find "$dest" -type l -print -quit | grep -q .; then
  echo "Pages artifact contains a symbolic link" >&2
  exit 1
fi
echo "Prepared validated committed site artifact at $dest"
