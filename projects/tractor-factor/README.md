# Tractor Factor · Roadworthy?

A 73.2-second farm safety film about the Tractor Factor example mod for
OpenGGF. We got a tractor through the loops in Emerald Hill and Green Hill.
We also found out that Knuckles has some fairly strong views on the use
of poultry in aviation.

The film uses the [all-mods build at 6884299450](https://github.com/OpenGGF/OpenGGF/tree/6884299450f10138f80c3dece22bf168e45c3672/examples/tractor-factor).
The World Tour draws 87 stops from all four games when they're installed.
The film samples the route using separate gameplay takes.

| Start here | What it contains |
| --- | --- |
| [Production notes and rebuild](sources/promo/README.md) | Direction, decisions, dependencies and commands |
| [Controller recipes](sources/promo/inputs/) and [capture driver](sources/promo/SafetyFilm.java) | 28 fresh boots through Extras |
| [Take inventory](sources/promo/inventory.json) | The 13 used takes, rejected attempts, outcomes and hashes |
| [Edit list](sources/promo/edit-list.json) and [picture edit](sources/promo/edit.py) | Frame ranges, measured events, shot changes and camera moves |
| [Parts shoot](sources/promo/Letterpress.java) | The shed models and icons used for the catalogue |
| [Sound edit](sources/promo/mix.json) and [captions](sources/promo/effects.en.srt) | Music, gameplay effects, added cues and English sound captions |
| [Chapters](sources/promo/chapters.ffmeta) and [checks](sources/promo/verified.json) | Ten chapters and measurements for the 1080p60 master |
| [First workprint](sources/promo/revisions/first/) | Superseded edit, sound and review scripts |

The local production root is `tractor-factor/promo` in the [root map](../../catalog/roots.json).
Run `python3 tools/catalog.py assets tractor-factor` from the archive root
to locate the external material. The captures, finished video, game assets,
fonts, recordings and packaged build stay outside Git. See the
[archive policy](../../docs/archive-policy.md) for scope and rights.
