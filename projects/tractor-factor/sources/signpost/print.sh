#!/usr/bin/env bash
# Extract from a private boot, the supplied cartridge and the official media kit.
set -euo pipefail
unset DISPLAY WAYLAND_DISPLAY
export LIBGL_ALWAYS_SOFTWARE=true LP_NUM_THREADS=2
dir="$(cd "$(dirname "$0")" && pwd)"
cd "$dir"
host=$(mktemp -d "$TMPDIR/press-XXXXXXXX")
mkdir -p "$host/mods" art/brand
printf '%s\n' '{"formatVersion":1,"entries":[{"id":"tractor-factor","enabled":true,"order":0}]}' > "$host/mods/modstate.json"
javac -proc:none -cp "$JAR" -d "$host" SafetyFilm.java Letterpress.java
(cd "$host" && java -Xmx1300m -Djava.io.tmpdir="$TMPDIR" -Djava.awt.headless=true -Dopenggf.headless.gl=surfaceless-egl -cp "$host:$JAR" com.openggf.tools.Letterpress "$BASE" "$dir/art")
ffmpeg -nostdin -v error -threads 2 -c:v libvpx-vp9 -i "$MEDIA/projects/brand/kit/openggf-flourish-in-idle-out-alpha.webm" -filter_threads 1 -vf 'scale=744:-1:flags=area,format=rgba' -threads 2 -start_number 0 -y 'art/brand/%03d.png'
