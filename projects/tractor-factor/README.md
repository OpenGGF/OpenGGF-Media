# Tractor Factor · Roadworthy?

We made a farm safety film about the Tractor Factor example mod for OpenGGF.
We got a tractor through the loops in Emerald Hill and Green Hill. We also
found out that Knuckles has some fairly strong views on the use of poultry
in aviation.

At the finish, the sign now gives the credit to the tractor. The results
screen still gives it to Sonic. We've left them to sort it out.

## Advent bonus · 59.817 seconds

We fitted a jet, lined the tractor up with two rows of spikes and put the
emergency duck in charge of the test.

The [Advent edit](sources/advent/README.md) has separate landscape and portrait
compositions, a boost test in Angel Island and a tour of the parts that give
you 64 possible builds. It uses
[20 controller recipes](sources/advent/inputs/) with
[OpenGGF cacc2e9fb2](https://github.com/OpenGGF/OpenGGF/tree/cacc2e9fb260593d00c3b1c987eb8fd5d7d90448/examples/tractor-factor).
The [edit list](sources/advent/edit-list.json) identifies the takes on screen.
The [verification report](sources/advent/verified.json) covers timing, sound
and both fades to black. The [delivery hashes](sources/advent/SHA256SUMS)
identify the two masters and six covers. The footage stays outside the archive.

## Signpost cut · 73.2 seconds

The signpost cut uses the [all-mods build at ff0f508f7a](https://github.com/OpenGGF/OpenGGF/tree/ff0f508f7ae74eac6e8c0a487121f06a77f20328/examples/tractor-factor).
The World Tour draws 87 stops from all four games when they're installed.
The film samples the route using separate gameplay takes.

| Start here | What it contains |
| --- | --- |
| [Production notes and rebuild](sources/signpost/README.md) | Direction, dependencies, commands and timing of the new shot |
| [Controller recipes](sources/signpost/inputs/) and [capture driver](sources/signpost/SafetyFilm.java) | 17 fresh boots through Extras |
| [Take inventory](sources/signpost/inventory.json) | 12 picture takes, one for sound and four more to check the signs |
| [Four finishes](sources/signpost/signposts.py) and [measurements](sources/signpost/signposts.json) | How to compare the tractor in all four games |
| [Edit list](sources/signpost/edit-list.json) and [picture edit](sources/signpost/edit.py) | Frame ranges, measured events, shot changes and camera moves |
| [Parts shoot](sources/signpost/Letterpress.java) | The shed previews and icons used for the catalogue |
| [Sound edit](sources/signpost/mix.json) and [captions](sources/signpost/effects.en.srt) | Music, gameplay effects, added cues and English sound captions |
| [Chapters](sources/signpost/chapters.ffmeta), [checks](sources/signpost/verified.json) and [checksums](sources/signpost/masters/SHA256SUMS) | Ten chapters, the 1080p60 master, both stills and the mix |
| [Original cut](sources/promo/README.md) and [first workprint](sources/promo/revisions/first/) | Earlier edits and all 28 original controller recipes |

The [root map](../../catalog/roots.json) lists `tractor-factor/advent`,
`tractor-factor/signpost` and `tractor-factor/promo` for the three edits. Run
`python3 tools/catalog.py assets tractor-factor` from the archive root
to locate the external material. The captures, finished video, game assets,
fonts, recordings and packaged build stay outside Git. See the
[archive policy](../../docs/archive-policy.md) for scope and rights.
