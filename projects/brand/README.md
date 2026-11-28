# OpenGGF brand kit

The project's logo, avatar, animated flourish and channel banner, with the generator and inputs that make them.
These replace the old blue circular logo (the engine's `icon/openggf-256.png`) on all media from 2026-11-17.
The O has been hollow (cut through to the background, a navy crescent from the rim inside the hole) since 2026-11-19.

## The kit

| File | Use |
| --- | --- |
| [`openggf-avatar-yellow-checker-1024.png`](kit/openggf-avatar-yellow-checker-1024.png) / [`.svg`](kit/openggf-avatar-yellow-checker.svg) | Profile picture and icon everywhere (YouTube, X, Bluesky, Discord, Facebook, GitHub). Sized for a circle crop; a square crop also works |
| [`openggf-avatar-circle-1024.png`](kit/openggf-avatar-circle-1024.png) | The avatar with a round alpha mask, for the badge in videos |
| [`openggf-wordmark.svg`](kit/openggf-wordmark.svg) / [`-2400.png`](kit/openggf-wordmark-2400.png) | The logo, still and transparent: banners, headers, thumbnails, end cards |
| [`openggf-wordmark-flourish-animated.svg`](kit/openggf-wordmark-flourish-animated.svg) | Animated logo (quills and twin tails) for web pages |
| [`openggf-flourish-in-idle-out-alpha.webm`](kit/openggf-flourish-in-idle-out-alpha.webm) | Animated logo over video: arrives, idles once, leaves (VP9 with alpha, 60 fps) |
| [`openggf-flourish-idle-loop-alpha.webm`](kit/openggf-flourish-idle-loop-alpha.webm) | The idle loop alone; it repeats seamlessly |
| [`openggf-flourish-in-idle-out.mp4`](kit/openggf-flourish-in-idle-out.mp4) | Preview of the flourish on a plain background |
| [`openggf-youtube-banner-2048x1152.png`](kit/openggf-youtube-banner-2048x1152.png) | YouTube channel banner |

Colours: white `#ffffff`, yellow `#ffd81f`, cobalt `#2f6bff`, navy shadow `#0c32a4`; the avatar's checker is
`#ffc626` on the yellow, at 45°. The banner's tagline is Lilita One.

## Usage rule

The logo is the plain wordmark: no quills, no tails. The quills (on the O) and the twin tails (off the F) appear only
animated, in videos, promotion and the engine README, out of caution over how strongly they signal the characters.
The avatar, a still quilled O, is the one agreed exception. Any other still use of the quills or tails needs the
owner's agreement first.

## Where it is in use

- Discord bot (OpenGGF-Bot) profile picture: the yellow-checker avatar, set 2026-11-28.
- Engine README: `docs/assets/brand/openggf-logo-animated.svg` in OpenGGF (PR 333, then PR 385 for the hollow O,
  merged 2026-11-27 as `679a347b0f`). That copy adds a rule that stops the quills for viewers who ask for reduced
  motion; the generator here does not produce that rule yet.
- The advent campaign keeps its own copy in OpenGGF-Campaign `brand/`, identical to this kit on 2026-11-28.

## How it was made

GPT-6.1 Sol drew wordmark concepts as flat colours on magenta (2026-11-12). The owner chose
`vec-c-quills-cobalt` (white "Open", yellow "GGF", cobalt outline) and the twin tails of `vec-c-quills-tails`;
both are in [`sources/concepts/`](sources/concepts/). Every other typeface tried was rejected, so the letters keep the
project's own heavy rounded forms.

[`sources/tools/wordmark.py`](sources/tools/wordmark.py) redraws the letters from the concept rather than merely
tracing them ([`wordmark_clean.py`](sources/tools/wordmark_clean.py): true lines, shared heights, exact ovals, one G
drawn twice), traces the quills and tails ([`trace_logo.py`](sources/tools/trace_logo.py)), and writes the still and
animated wordmarks, the flourish clips and the avatars. Its docstring describes the flourish (in, idle loop, out).
The tools come from the promo repo `openggf-release-promo` at `91b4528`, where they expect the concepts in
`out/art/sol/` and write to `out/art/vector/` and `out/art/avatar/`. They need Python with numpy, scipy, Pillow and
potracer, plus `rsvg-convert` and `ffmpeg`.

The 2400 px wordmark is `wordmark.render(<openggf-wordmark.svg>, 2400)`. The circle avatar is the yellow-checker
avatar under a round alpha mask, made in the campaign thread; no script for it was kept.

The banner is [`sources/banner/banner.html`](sources/banner/banner.html) over [`bg.svg`](sources/banner/bg.svg) (the
avatar's checker at banner size), captured at 2048×1152 in a headless browser. The page refers by absolute `file://`
path to the promo repo's `out/art/fonts/LilitaOne-Regular.ttf` and `out/art/brand-kit/openggf-wordmark.svg`; point
those at the font and at `kit/openggf-wordmark.svg` to rebuild it.

Options shown on the way and rejected (other avatar backgrounds, the tightest fit, sunbursts, GGF beside or under
the O) stay in the promo repo's `out/art/avatar/` and `out/art/vector/` and are listed in the external catalog.

## Ownership

The OpenGGF project owns these graphics: the wordmark's letters, colours and layout, the avatar's composition and
checker, the banner, and the animation work.

The OpenGGF project makes no claim to the quill and twin-tail motifs. They nod to Sega's characters, and
Sonic the Hedgehog, Miles "Tails" Prower and related marks belong to Sega. This is why the plain wordmark is the logo
and the motifs appear only in the animated flourish and the avatar. Nothing in this folder should be offered as
granting rights to them.

No licence has been chosen for this artwork yet (2026-11-28). The engine is GPL-3.0-only. Whether this artwork
follows the engine's licence or takes a licence written for art is the owner's decision.
