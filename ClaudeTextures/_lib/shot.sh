#!/bin/sh
# Browser screenshots of the preview page (needs the server on port 8137, see PROGRESS.md).
# usage: shot.sh <model> key=query ...   ->  ../preview/shots/<model>-<key>.png
CH=$(ls -d $HOME/.cache/ms-playwright/chromium_headless_shell-*/chrome-headless-shell-linux64/chrome-headless-shell | tail -1)
D=$(cd "$(dirname "$0")/.." && pwd)
m=$1; shift
for kv in "$@"; do
  k=${kv%%=*}; q=${kv#*=}
  "$CH" --no-sandbox --hide-scrollbars --window-size=960,600 --enable-unsafe-swiftshader --use-angle=swiftshader --virtual-time-budget=25000 \
    --screenshot="$D/preview/shots/$m-$k.png" "http://127.0.0.1:8137/ClaudeTextures/preview/index.html?clean&m=$m&$q&t=$(date +%s%N)" >/dev/null 2>&1
done
