# Will It Run? mod showcase

A 70.9-second showcase of *Will It Run?*, the example mod that plays Doom inside OpenGGF. It was approved by
the project owner on 24 December 2026 and is public on YouTube: [16:9](https://youtu.be/TqnMw2omJNw) and
[9:16](https://youtube.com/shorts/_qlNxI79zio). Produced by Claude Opus 5.6.

The film answers one question. A comment by @Redz-f3d asks "Podrá correr doom?" over Emerald Hill, the picture melts
into Doom, and the same moment comes back with Sonic. The rest shows Doom as a mod, one of the shareware WAD's own
demos, the Sonic look being switched on, five zones, the shotgun made from an old OpenGGF sound bug, and the Death Egg.

| File (external) | SHA-256 |
| --- | --- |
| `will-it-run-16x9.mp4` | `48c7f265d2c1a8c4259329d257ed01e96b84cbb5bf5dd4a0660ba7bbe40ad220` |
| `will-it-run-9x16.mp4` | `ff20de7808f7d2e9e99f9281879f0bc7d15431fbbd096cb15718aefde5799dc5` |

Both are 60 fps with 4,254 frames, -15.1 LUFS and -1.9 dBTP. Sound was checked by measurement.

## Rebuild

- [`gen.py`](sources/source/gen.py) places every shot on the beat and writes [`will-it-run.toml`](sources/source/spec/will-it-run.toml).
  [`house_style.py`](sources/source/hs/house_style.py) renders that file, and [`verify_wir.py`](sources/source/hs/verify_wir.py)
  compares the result with the takes. [`finish.sh`](sources/source/finish.sh) runs the render and both checks; its last step calls the script left out below.
- [`wir_thumbs.py`](sources/source/hs/wir_thumbs.py) makes the six covers and [`mkcopy.py`](sources/source/mkcopy.py) the copy.
- [`cap2.sh`](sources/source/cap2.sh) and [`take2.sh`](sources/source/take2.sh) record a take, one picture per tick, with
  the effects on their own track. The scripted input is in [`routes`](sources/source/routes).
- The house style also needs `tools/media/promo_kit.py` from the engine repository and the Fira Sans fonts.
- Paths in these files are the ones used during production.

## Takes

| Prefix | Mod commit | Shows |
| --- | --- | --- |
| `t-` | before `01f6b1975f` | Doom's own look, and the Emerald Hill opening |
| `u-` | `01f6b1975f` | the Sonic look with Sonic's dirt and hurt pictures |
| `x-` | `1f574a73bd` | the same, with fallen Egg Robos in place of Doom's dead marines |

The `x-` takes, and one earlier take, came from a copy of the mod with its automatic 50 Hz detection removed. That
detection reads the wall clock, so a slow capture could switch to PAL speed and drift out of time. The gameplay and
sound are otherwise the same: [`cmp.py`](sources/source/cmp.py) and [`cmpx.py`](sources/source/cmpx.py) compare the sets.

## Not included

The upload packet and the script that wrote it are internal and are left out. The footage, music, ROMs, the Doom shareware WAD, fonts and pictures taken from the games stay outside Git. The catalog
lists where the external files are. Doom belongs to id Software, and Sonic the Hedgehog belongs to Sega.
