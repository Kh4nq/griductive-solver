#!/bin/sh
# usage: shot.sh <html> <png> [w] [h] [hash]
CH=$HOME/.cache/ms-playwright/chromium-1254/chrome-linux64/chrome
f=$(realpath "$1"); w=${3:-1280}; h=${4:-720}
timeout 90 "$CH" --headless=new --no-sandbox --disable-gpu --hide-scrollbars --virtual-time-budget=${VT:-4000} \
  --screenshot="$2" --window-size=$w,$h "file://$f${5:+#$5}" >/dev/null 2>&1; echo "$2"
