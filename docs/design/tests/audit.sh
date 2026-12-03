#!/bin/sh
# usage: audit.sh file.html [light|dark]  -> prints the audit JSON
f="$1"; t="${2:-light}"
tmp="${f%.html}.audit.html"
sed 's#<script src="map.js"></script>#<script src="map.js"></script><script src="audit.js"></script>#' "$f" > "$tmp"
"/c/Program Files (x86)/Microsoft/Edge/Application/msedge.exe" --headless=new --disable-gpu --window-size=$((${3:-1440}+26)),$((${4:-900}+93)) --virtual-time-budget=5000 --dump-dom "file:///$(cygpath -m "$tmp")?audit=1&theme=$t" 2>/dev/null | sed -n 's#.*<pre id="audit">\(.*\)</pre>.*#\1#p'
rm -f "$tmp"
