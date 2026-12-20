# Tractor Factor · Roadworthy?

Can you get a tractor through the loop in Emerald Hill? Yes. Can you get it
through a safety inspection? We probably shouldn't have let Knuckles do that.

This is OpenGGF's first farm safety film, made from the
[Tractor Factor example mod](https://github.com/OpenGGF/OpenGGF/tree/6884299450f10138f80c3dece22bf168e45c3672/examples/tractor-factor).
The cut runs for 73.2 seconds at 1920 × 1080, 60 fps, with stereo sound, ten chapters
and optional English sound captions. There's a little bit after the credits.

The [edit list](edit-list.json) maps each shot to its take, frame range, camera
cuts and outgoing handles. All frame numbers start at zero and exclude the end.
[Inventory](inventory.json) records 60,470 frames across 28 takes. The cut uses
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
most shots. Sky Chase and The Doomsday use 320 to keep their native right edges.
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
selection, Tails' spanner and thumbs-up, both loops, the verdict and the next
act are recorded game events. The same `spring` take supplies the Green Hill
loop, the finish, the inspection and the start of Act 2. The edit cuts out
part of the tally and the wait in the yard.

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
| 52s | Follow the signpost as it spins. Let the game decide the result. |
| 56s | Frame the pass card in a medal and give it time to look conclusive. |
| 60s | Leave the inspector's two honks alone. The next act starts with no upgrades. |
| 64s | Return to the farm at dusk. The rear wheel comes through on its own. |
| 68s | Wait for the other wheel, then take the picture to black. |
| 72s | The duck still works. |

The first Emerald Hill take put a shield over the tyres. A narrower Green Hill
clear lost the hen and gave us a different verdict. Both survive in the inventory.
The [first workprint sources](revisions/first/) preserve the earlier mix and
picture decisions. To study that version, overlay those files on a separate
copy of the production. Keep its output separate. The final cut brings the
barn dance down, makes the duck selection easier to follow, tags BT.709
explicitly and adds the optional captions.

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

* Use [OpenGGF at 6884299450](https://github.com/OpenGGF/OpenGGF/tree/6884299450f10138f80c3dece22bf168e45c3672)
  for the engine, example mod and `tools/media/promo_kit.py`. The local
  all-mods JAR used here contains `openggf-bundled/tractor-factor-0.1.0.jar`
  with SHA-256 `3b20d945ff97dce1adbaa8df29036f02904deb225199856e1699f83cce9ad3ca`.
  The [build guide](https://github.com/OpenGGF/OpenGGF/blob/6884299450f10138f80c3dece22bf168e45c3672/docs/project/release-publishing.md)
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
agent-run --cores 5 --mem 1800M --est 5m -- bash capture.sh \
    bare chalet croft dance double factory island orchard palm plane spring stars vacuum
bash print.sh
bash score.sh
```

For all the scouting takes as well, run the capture once in a fresh directory
with every stem in `inputs/` as an argument. Then use `python3 slate.py --inventory`
in place of `python3 slate.py` below. Keep the original inventory for comparison.
Paths inside the camera and sound files are relative to this directory.

```bash
python3 mix.py
python3 slate.py
agent-run --cores 10 --mem 2240M --est 76s -- python3 render.py
agent-run --cores 3 --mem 280M --est 85s -- bash projection.sh > "$TMPDIR/screening.log" 2>&1
agent-run --cores 7 --mem 2350M --est 60s -- python3 audit.py "$TMPDIR/screening.log"
python3 -c "from edit import render_frame; render_frame(336).save('masters/Tractor-Factor-Roadworthy.png', optimize=True)"
```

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
