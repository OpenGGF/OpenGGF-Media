#!/usr/bin/env bash
# Render Hill Top and editorial cues from the player's Sonic 2 REV01 cartridge.
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p audio
chip() {
  java -Xmx512m -Djava.awt.headless=true -cp "$JAR" com.openggf.tools.audio.FmSfxRenderTool --game s2 --rom "$BASE/s2.gen" --rate 48000 --out audio --paced "$@"
}
chip --music 94 --max-seconds 95
for id in c3 ab ba bd c5 e4 bc; do chip --sfx "$id" --max-seconds 3; done
python3 "$GAME"/tools/media/promo_kit.py beats audio/s2-music-94-paced.wav
