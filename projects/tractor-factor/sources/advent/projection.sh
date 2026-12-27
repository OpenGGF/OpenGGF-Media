#!/usr/bin/env bash
# Validate a whole decode and normal-speed playback through null devices.
# Based on the original Roadworthy? projection. This is not a listening test.
set -euo pipefail
cd "$(dirname "$0")"
: "${DEST:?set DEST to the production root}"
mkdir -p "$DEST/checks"
for fmt in 16x9 9x16; do
  path="$DEST/delivery/OpenGGF-Tractor-Factor-$fmt.mp4"
  ffmpeg -v error -xerror -nostdin -threads 2 -filter_threads 1 -i "$path" -f null -
  echo "Decoded $fmt"
  mpv --no-config --load-scripts=no --script=projection.lua --terminal=yes --no-input-terminal \
      --no-input-default-bindings --no-sub-auto --no-sub --vo=null --ao=null --hwdec=no --vd-lavc-threads=2 \
      --no-osc --no-osd-bar --term-status-msg= --no-resume-playback --pause=no --speed=1 --framedrop=no "$path" \
      | grep 'ROADWORTHY reason=' | tee "$DEST/checks/playback-$fmt.txt"
done
