# Tractor Factor · Advent bonus

We put a “This way up” label on the tractor. That sorted out the loop.

This is the 59.817-second cut of [Roadworthy?](../signpost/README.md) for the
OpenGGF 0.8 Advent calendar. It has two compositions, 1920 × 1080 and 1080 × 1920.
Both run for 3,589 frames at 60 fps. The 73.2-second film and all its sources
are still in the [previous production](../signpost/).

## What went into it

The [capture driver](SafetyFilm.java) ran against the all-mods JVM build at
[OpenGGF cacc2e9fb2](https://github.com/OpenGGF/OpenGGF/tree/cacc2e9fb260593d00c3b1c987eb8fd5d7d90448/examples/tractor-factor).
It boots the application in a fresh profile, enables Tractor Factor and uses
the master title, Extras and the shed. It reads the camera, selected part,
gauge, position and spike counter after each presentation. Controller inputs
do the driving. No character, ring, upgrade or collision state is injected.

The [inventory](inventory.json) covers 20 takes and 39,289 presentation frames.
Twelve takes provide the pictures. The other eight document scouting and
controls, including a third run of the spike test. Each take has a lossless
FFV1 picture stream, 800 stereo sample pairs per frame at 48 kHz and the state
log. The HUD and menus come from the game. We recorded with level music down.
The first film's separate product shoot supplies the moving previews, part
icons, tyre and sound cues. See [Letterpress.java](../signpost/Letterpress.java)
and [the external input manifest](dependencies.csv).

| Scene | What to look for |
| --- | --- |
| Emerald Hill | The packing label follows the recorded surface angle. The wheels go over the top. |
| Palmtree Panic | Five ring pickups start Tails' first visit. He fits the part and gives a thumbs-up. |
| The horn | Leave the real choice between a disco biscuit and an emergency duck on screen. |
| Parts bench | Two choices at each of six stops give 64 builds. The preview uses the actual fitted parts. |
| Angel Island | Two real runs start with 25 rings at the test. Coast into the spikes and lose all 25. Hold boost and break two rows. |
| World Tour | Green Hill, Chemical Plant, Mushroom Hill and Stardust Speedway run together. With all four games the tour has 87 stops. The shed also lists CD time periods separately. |
| The field | Start at IceCap, take off over Sky Chase and point back at the planet from The Doomsday. The rocks pass in front of the pointer. |
| The inspection | The sign credits the tractor. The results screen credits Sonic. Give Knuckles time for a second opinion. |
| Retest | Green Hill Act 2 starts with the bare tractor. One tyre and the duck make it into the credits. |

The [edit list](edit-list.json) uses zero-based 60 Hz frame numbers. Every
range includes its start and excludes its end. Handles supply the outgoing
picture during a wipe. The mobile edit keeps a complete view above the detail
lens when a menu, gauge or result matters. The parts counter, labels,
controller lights, spike counts, pointer and warranty stamp are editorial.
[The final compositing pass](edit.py) follows the engine's screen fade. It
subtracts red, green and blue in succession, seven steps apiece, on every
layer. The incoming inspection is already fading up in the game. Only its
surrounds, text and inset brackets need the second pass.

### Driving the spike test

The [input recipes](inputs/) list width, zone, zero-based act, maximum driving
frames, part choices, title wait, selection delay and steering. Height is 224.
`auto` lets Tails pick. H and P request harvest or protection. A suffix such as
`:126` gives the reader more time at the third choice. `drive` holds right and
jumps if obstructed, `coast` holds right, and `hold` releases the controls.
After `@`, each `start:end:mask` overrides the controls for that range of
driving steps. Menus and loading use presentation frames on a separate clock.

| Right | Down | Left | Up | Jump | Enter | Boost |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 2 | 4 | 8 | 16 | 32 | 64 |

[Coast](inputs/unarmed.txt), [hold](inputs/power.txt) and
[release early](inputs/lift.txt) differ only in the boost interval. The first
row breaks at recorded frame 795, the second at 806. Releasing early leaves
one row. The film offsets the two views by 62 frames to show the spill first.
The sound follows the top or left run, then the other. The four-way tour
uses only Green Hill's effects.

[The mix](mix.json) uses the existing Hill Top Zone performance from Sonic 2
and the first film's isolated sounds. The engine supplies each take's native
effects. The music dips for the duck and the two flat honks. The two files
share the same audio. They carry [11 chapters](chapters.ffmeta) and
[26 optional English sound captions](effects.en.srt).

## Rebuild

Use a writable copy of this directory. The scripts write updated manifests
beside themselves. Preserve the originals. These instructions assume Linux,
Bash, Java 25, Python 3.14, FFmpeg and ffprobe with FFV1, libx264 and AAC,
mpv with Lua, and rsvg-convert. The production used FFmpeg 9.0.2 and mpv 0.42.
The picture path needs no desktop. Capture uses surfaceless EGL and the
engine's no-device audio backend.

Set `DEST` to an absolute working root containing the external `inputs/`
and `captures/` folders listed in the [archive map](../../../../catalog/roots.json).
Set `ROAD` to the earlier signpost production with its `audio/` and `art/`.
Use a fresh, disk-backed working directory for `WORK`. The script checks the
engine, three fonts, two brand files and the external signpost material.
The input list includes all 672 poses of the original seven-level preview.

```sh
export DEST=/path/to/advent-copy ROAD=/path/to/signpost
export WORK=/path/to/empty-scratch TMPDIR=/path/to/empty-scratch
export FONTS="$DEST/inputs/fonts" BRAND="$DEST/inputs/brand"
export JAR="$DEST/inputs/OpenGGF-cacc2e9fb.jar" TAKES="$DEST/captures"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
mkdir -p "$WORK"
python3 -m venv "$WORK/venv"
. "$WORK/venv/bin/activate"
python -m pip install -r requirements.txt
python dependencies.py
```

To capture again, supply your own matching local originals in `BASE`.
The original library held `s1.gen`, `s2.gen`, `s3k.gen` and
`Sonic CD (USA).chd`. The driver checks for the same 136 available entrances.
The mod itself only needs one supported game. Use an empty captures directory.
Skip this step if using the original takes.

```sh
export BASE=/path/to/local-library
for recipe in inputs/*.txt
do
  name=${recipe##*/}
  bash capture.sh "${name%.txt}"
done
```

Prepare the two pictures and the shared mix, then check the finished muxes.
Run long jobs through the machine's normal queue where applicable.

```sh
python timeline.py
python prepare.py
python mix.py
python render.py 16x9 9x16 --threads 3
python captions.py
python covers.py
bash projection.sh
python verify.py
(cd "$DEST/delivery" && sha256sum *.mp4 thumbnails/*.png > SHA256SUMS)
```

[The checks](verified.json) record the source clock, every decoded picture
against a reduced pre-encode reference, cuts, chapter times, caption text,
audio correlation, loudness and playback. Each full black is a keyframe.
The verifier compares the game's static header with the editorial fade over
all 22 positions, then checks both blackouts at full resolution. Normal-speed
mpv playback uses null outputs. Sound verification was by measurement, with no
listening pass. Encoder versions and thread counts may change file hashes.

[The covers](covers.py) have three variants in each format, all made from the
recorded loop or the mod's existing art. The [eight delivery hashes](SHA256SUMS)
refer to files relative to the external delivery directory. No game data,
artwork, binaries, fonts, audio or videos are included in this archive.
