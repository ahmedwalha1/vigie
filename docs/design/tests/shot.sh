#!/bin/sh
# usage: shot.sh file.html out.png [width height]
"/c/Program Files (x86)/Microsoft/Edge/Application/msedge.exe" --headless=new --disable-gpu --hide-scrollbars --force-device-scale-factor=1 --window-size=${3:-1440},${4:-900} --virtual-time-budget=4000 --screenshot="$(cygpath -w "$2")" "file:///$(cygpath -m "$1")$5" >/dev/null 2>&1
