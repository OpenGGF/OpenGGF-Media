#!/usr/bin/env bash
# Every take starts at the application with a fresh profile. The film never sets game state.
set -euo pipefail
unset DISPLAY WAYLAND_DISPLAY
export LIBGL_ALWAYS_SOFTWARE=true LP_NUM_THREADS=2
ROOT="$(cd "$(dirname "$0")" && pwd)"
: "${JAR:?set JAR}" "${BASE:?set BASE}" "${TMPDIR:?set TMPDIR}"
: "${TAKES:?Set TAKES to your lossless output directory}"
mkdir -p "$TMPDIR/film-classes" "$TAKES"
javac -J-Djava.io.tmpdir="$TMPDIR" -proc:none -cp "$JAR" -d "$TMPDIR/film-classes" "$ROOT/SafetyFilm.java"
for take in "$@"; do
  IFS=' ' read -r width zone act length route title think steer < "$ROOT/inputs/$take.txt"
  path="$TAKES/$take"
  test ! -e "$path"
  wd=$(mktemp -d "$TMPDIR/boot-$take-XXXXXX")
  mkdir "$wd/mods"
  printf '%s\n' '{"formatVersion":1,"entries":[{"id":"tractor-factor","enabled":true,"order":0}]}' > "$wd/mods/modstate.json"
  echo "Filming $take in $zone"
  ( cd "$wd" && java -Xmx1650m -XX:ActiveProcessorCount=3 -Djava.io.tmpdir="$TMPDIR" -Djava.awt.headless=true -Dopenggf.headless.gl=surfaceless-egl -cp "$TMPDIR/film-classes:$JAR" com.openggf.tools.SafetyFilm "$BASE" "$path" "$width" "$zone" "$act" "$length" "$route" "$title" "$think" "$steer" ) > "$TMPDIR/$take.stdout" 2>&1 || { tail -38 "$TMPDIR/$take.stdout";exit 1; }
  tail -5 "$TMPDIR/$take.stdout"
  ffmpeg -nostdin -v error -threads 1 -f s16le -ar "$(cat "$path/sample-rate.txt")" -ac 2 -i "$path/native.s16" -c:a pcm_s16le "$path/sfx.wav"
  mv "$path/native.s16" "$wd/converted.s16"
  ffprobe -v error -show_entries stream=codec_name,r_frame_rate,width,height:format=duration -of compact "$path/film.mkv"
done
