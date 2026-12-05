#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
name=vosk-model-small-ru-0.22
mkdir -p models
stage=$(mktemp -d models/.download.XXXXXX)
trap 'rm -rf "$stage"' EXIT
curl -fL --retry 2 "https://alphacephei.com/vosk/models/$name.zip" -o "$stage/model.zip"
echo "961d5ff98a17f4aa6de69864d0aa71fa5bac682301d2b5d17a3f24c5c99a46d4  $stage/model.zip" | sha256sum -c -
unzip -q "$stage/model.zip" -d "$stage"
if [[ ! -e models/$name ]]; then mv -T "$stage/$name" "models/$name"; fi
