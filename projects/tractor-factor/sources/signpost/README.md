# Tractor Factor · Roadworthy?

The sign says the tractor passed. The game says Sonic passed.
Knuckles has asked to speak to both of them.

This is OpenGGF's first farm safety film, made from the
[Tractor Factor example mod](https://github.com/OpenGGF/OpenGGF/tree/ff0f508f7ae74eac6e8c0a487121f06a77f20328/examples/tractor-factor).
The cut runs for 73.2 seconds at 1920 × 1080, 60 fps, with stereo sound, ten chapters
and optional English sound captions. There's a little bit after the credits.

The [edit list](edit-list.json) maps each shot to its take, frame range, camera
cuts and outgoing handles. All frame numbers start at zero and exclude the end.
[Inventory](inventory.json) records 55,160 frames across 17 takes. The cut uses
12 for picture and one more for the barn dance. They're excerpts. The 87 stops
refer to the World Tour with all four games available. Counting CD time periods
separately gives the 136 entrances the capture driver expects in the shed.
The mod itself only needs one game.

## How it was shot

[SafetyFilm.java](SafetyFilm.java) boots the packaged JVM build with a fresh
profile for every take. It drives the title screen, Extras, Tractor Factor and
the shed using key presses. It reads the camera, player and garage after each
presentation frame. It never writes positions, parts, rings or level state.
Recording begins on the mod title. Every presentation step supplies one FFV1
picture and 800 stereo sample pairs. Level music is off. The game, the mod and
their sound effects keep running at normal speed.

Each [input file](inputs/) gives width, zone, zero-based act, driving frame limit,
parts policy, title wait, menu delay and steering. Height is 224. Width is 400 in
most shots. Sky Chase, The Doomsday and the four extra finish takes use 320.
The driver releases a key between taps. `auto` lets Tails choose. An H/P string
requests harvest or protection for each slot. `drive` holds right and jumps if
stuck. `hold` releases the controls. An `@` list overrides the default on
`start:end:mask` ranges of driving steps, excluding menu waits. The mask uses
right 1, down 2, left 4, up 8, jump 16 and Enter 32.

The recorded `state.csv` is authoritative for each input and outcome. A right
tap on the first frame of a menu can be ignored. In `bare` one protection choice
registered and the shield was already gone by the loop. The `guards` column
counts protection choices. To follow the IceCap camera, account for vertical
wrapping. [survey.py](survey.py) and [boards.py](boards.py) are the scouting tools.

[Letterpress.java](Letterpress.java) runs a separate product shoot. It asks
the mod for the shed previews, icons, title art and cues, and reads the Sonic 2
title tiles through the engine. The parts catalogue, stamps, gauges, moving
label, medal, credits and last duck are editorial. The ring pickups, part
selection, Tails' spanner and thumbs-up, both loops, the winning tractor portrait,
the verdict and the next act are recorded game events. The same `spring` take supplies the Green Hill
loop, the finish, the inspection and the start of Act 2. The edit cuts out
part of the tally and the wait in the yard.

## Who actually passed?

The engine puts the little red tractor on the sign. At 52 seconds the camera
moves in on Green Hill. Hold the empty seat for an extra beat before cutting to
the result. Sonic still gets the credit. The close-up runs from `spring` frame
2421 up to, but excluding, 2631. Master frame 3296 is the still.

[Four finishes](signposts.py) compares the portrait in four lossless recordings.
It numbers the colours in order of first use so the check still works when the
game changes the palette. It checks all 1,440 opaque pixels against the pattern
of the mod's [drawing](https://github.com/OpenGGF/OpenGGF/blob/ff0f508f7ae74eac6e8c0a487121f06a77f20328/examples/tractor-factor/src/main/java/tractor/FinishSign.java).
The [record](signposts.json) keeps the screen coordinates, RGB hashes and
inspection frames. The comparison sheet uses whole pixels at eight times size.

| Zone | Take | Frame | What happened |
| --- | --- | ---: | --- |
| Green Hill | [spring](inputs/spring.txt) | 2581 | The close-up in the film. |
| Emerald Hill | [double](inputs/double.txt) | 3710 | Keep driving after the loop. |
| Angel Island | [bounce](inputs/bounce.txt) | 5665 | Jump into the falling sign. It clears the monitor and pays out 100 points. |
| Palmtree Panic | [coastcd](inputs/coastcd.txt) | 3240 | Leave room for the foot of the post. |

We got the tractor out of the way on the second Angel Island run. It turned out
we'd parked in front of a monitor, which was also in the way. The first two
attempts, `harvest` and `parking`, are in the inventory with the successful jump.
These three runs and `coastcd` are for the comparison only.

## The cut

| Time | What changes and why |
| --- | --- |
| 0s | The THIS WAY UP label turns with the front of the tractor. The first test takes one loop. |
| 4s | A pass stamp gives way to the moving title and the farm safety film credit. |
| 8s | Palmtree Panic gives the ring counter room. Count the first five with Sonic. |
| 12s | Move in for the spanner and approval, then back out so Tails can leave the shot. |
| 16s | The parts menu opens. A pencil circles the choice just as the player moves right. |
| 20s | Leave the music low for the duck. Show the rest of the catalogue. |
| 24s | The counter doubles with each slot. The warranty runs out at 64. |
| 28s | Follow a complete Green Hill loop, then read the five bonus rings off the game. |
| 32s | Four moving views bring all four games into one tour. |
| 36s | IceCap introduces the next safety rule. Stay in the field. |
| 40s | The camera widens. The tractor is on a plane. |
| 44s | Leave the atmosphere. The helicopter hen is still working. |
| 48s | Point out the field on Earth before cutting home for the driving test. |
| 52s | Follow the spin. Give the tractor its moment before Sonic takes the credit. |
| 56s | Frame the pass card in a medal and give it time to look conclusive. |
| 60s | Leave the inspector's two honks alone. The next act starts with no upgrades. |
| 64s | Return to the farm at dusk. The rear wheel comes through on its own. |
| 68s | Wait for the other wheel, then take the picture to black. |
| 72s | The duck still works. |

The [original production](https://github.com/OpenGGF/OpenGGF-Media/tree/831165d39e20bc4a8733b4dd2b038e57fc9597d6/projects/tractor-factor/sources/promo)
keeps the earlier scouting runs, first workprint and first release of the film.
We drove all the routes used in the cut again for this version. The full
Green Hill and Emerald Hill finishes kept the original steering and sound.
Only the pixels inside the sign changed during those two finishes.

[Mix decisions](mix.json) use Hill Top from Sonic 2, music ID `94` in hex,
rendered through OpenGGF. Its 24 ticks per beat at tempo `BE` give 111.328125 BPM.
The band stops at frame 3492. Knuckles hits at 3546 and the horn plays at 3570
and 3595. The title dance comes back at frame 3675 from `dance` frame 191.
The wheel bounces and last quack are added cues. The two honks belong to the take.

## Rebuild in a private directory

Use a writable copy of this directory outside Git. Keep the archived text as
a reference. The scripts write local media, update reports and refuse to
overwrite a capture or an existing MP4. To recut from retained inputs, restore
`takes/`, `audio/`, `art/` and `support/` from the local catalogue and go
straight to the mix. A clean capture needs the following inputs.

* Use [OpenGGF at ff0f508f7a](https://github.com/OpenGGF/OpenGGF/tree/ff0f508f7ae74eac6e8c0a487121f06a77f20328)
  for the engine, example mod and `tools/media/promo_kit.py`. The local
  all-mods JAR used here contains `openggf-bundled/tractor-factor-0.1.0.jar`
  with SHA-256 `9f5c83e450ce8daf4dd348fa209a295044ea5c236e50bc5688a6705931b974cb`.
  The [build guide](https://github.com/OpenGGF/OpenGGF/blob/ff0f508f7ae74eac6e8c0a487121f06a77f20328/docs/project/release-publishing.md)
  covers the universal JVM and all-builtin-mods profiles. The manifest in
  [support.sha256](support.sha256) identifies the original private build,
  two rendered brand files and three Fira fonts. Rebuilds may have different
  container hashes. In the pinned engine checkout the build command is
  `python3 tools/testing/maven_queue.py -Dmse=off package -Puniversal-jar,all-builtin-mods -DskipTests -B`.
  The output used here is `target/OpenGGF-0.8.prerelease-jar-with-dependencies.jar`.
  If using a fresh build, set `JAR` to its absolute path and compare the
  support checksums only for files you have restored from this production.
* `BASE` names the folder containing your own `s1.gen` and `s2.gen` (World
  REV01), `s3k.gen` (locked-on) and `Sonic CD (USA).chd` (USA v5). Point
  the driver at the originals. Keep the media out of the production tree.
* `MEDIA` points at the root with `projects/brand/kit/` containing the 2400 px
  PNG wordmark and 60 Hz alpha WebM flourish. A fresh source checkout has
  the SVGs. See [the brand kit at the production revision](https://github.com/OpenGGF/OpenGGF-Media/tree/2a915fb3c52f4f119ffcc1e29327ad38a7189d04/projects/brand)
  for the render instructions. The plain mark appears on the opening credit.
  The moving flourish is reserved for the end.
* The production machine ran Linux, Java 25, surfaceless EGL with Mesa,
  Python 3.14.10, [these packages](requirements.txt), FFmpeg 9.0.2 with
  libvpx and libx264, ffprobe, mpv with Lua, and Bash. Fira Sans Bold and
  Fira Sans Compressed Heavy and Heavy Italic supply the editorial type.
  Use a virtual environment. Keep Python assertions enabled.

Set `GAME` to the pinned checkout, `BASE` to the existing game library and
`TMPDIR` to a fresh, disk-backed scratch directory. Use absolute paths.
These commands assume the private support files have been restored and
`agent-run` is available to schedule the longer jobs.

```bash
set -euo pipefail
export GAME BASE TMPDIR
export MEDIA="$PWD/support" JAR="$PWD/support/OpenGGF-universal-all-mods.jar"
export PROMO_FONT_DIRS="$PWD/support/fonts" PYTHONPATH="$GAME/tools/media"
export JAVA_TOOL_OPTIONS="-Djava.io.tmpdir=$TMPDIR -XX:ActiveProcessorCount=4"
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
sha256sum -c support.sha256
python3 -m pip install -r requirements.txt
agent-run --cores 5 --mem 1800M --est 7m -- bash capture.sh \
    bare chalet croft dance double factory island orchard palm plane spring stars vacuum \
    harvest parking bounce coastcd
bash print.sh
bash score.sh
```

Keep the archived inventory for comparison. To rebuild just the film, omit
the last four takes from the capture, run `python3 slate.py` without
`--inventory` and skip `signposts.py`. Paths inside the camera and sound files
are relative to this directory.

```bash
python3 mix.py
python3 slate.py --inventory
python3 signposts.py
agent-run --cores 10 --mem 2240M --est 76s -- python3 render.py
agent-run --cores 3 --mem 280M --est 85s -- bash projection.sh > "$TMPDIR/screening.log" 2>&1
agent-run --cores 7 --mem 2350M --est 60s -- python3 audit.py "$TMPDIR/screening.log"
python3 -c "from edit import render_frame; render_frame(336).save('masters/Tractor-Factor-Roadworthy.png', optimize=True)"
python3 -c "from edit import render_frame; render_frame(3296).save('masters/Tractor-Factor-Signpost.png', optimize=True)"
(cd masters && sha256sum -c SHA256SUMS)
```

[The master checksums](masters/SHA256SUMS) describe the original local files.
A different encoder or font build can change their hashes.

The MP4 muxer can mark its first timed text track as enabled despite a cleared
disposition. [render.py](render.py) checks the new file's track type, handler
name and flags before clearing that one enabled bit. The chapter track stays
intact. [audit.py](audit.py) checks both dispositions, recovers the 24 cues,
verifies frame times and chapter keyframes, compares all pictures with a second render and measures
audio against the selected takes. The first workprint comparison reduced
subsampled colour too early. The final check expands the picture to RGB at
full resolution before reducing both versions to 320 × 180.

[The verification record](verified.json) belongs to the local master identified
by its SHA-256. The no-device playback test measures timing and dropped frames.
Audio checks use the decoded waveform and loudness measurements. There was
no listening pass. The catalogue contains references to the external files.
No game media, rendered frames, music, fonts, JARs or footage are distributed here.
