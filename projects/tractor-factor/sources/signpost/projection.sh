#!/usr/bin/env bash
# Full decode and normal-speed automated playback, with no desktop or device.
set -euo pipefail
cd "$(dirname "$0")"
movie=masters/Tractor-Factor-Roadworthy.mp4
ffmpeg -v error -xerror -nostdin -threads 3 -i "$movie" -f null -
echo "Decoded all streams"
mpv --no-config --load-scripts=no --script=projection.lua --terminal=yes --no-input-terminal \
  --no-input-default-bindings --no-sub-auto --vo=null --ao=null --hwdec=no --vd-lavc-threads=3 \
  --no-osc --no-osd-bar --term-status-msg= --no-resume-playback --pause=no --speed=1 --framedrop=no "$movie"
