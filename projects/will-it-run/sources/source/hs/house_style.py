#!/usr/bin/env python3
"""OpenGGF 0.8 advent house style: one TOML spec per day -> a 16:9 and a 9:16 clip from the same timeline.

Purpose: lift every advent clip to one designed, consistent look. Each clip gets an animated intro card
(angled title-card bands, a bold DAY N block and a 25-door advent grid), explainer captions on every segment
(game tag + one line), an exit card (IN OPENGGF 0.7 / OUT NOW, or MOD API IN 0.8 / 25 DECEMBER on mod days / openggf.com / day counter / disclaimer),
one continuous ROM-rendered music bed with no audio splices, and a real vertical layout (comparisons stacked,
single footage cropped 1:1 from the source at >= 60% of the frame height).
Inputs: specs/dayNN.toml (see README.md), source videos or PNG frame directories, WAVs rendered by
OpenGGF's FmSfxRenderTool, the fonts in ./fonts.
Outputs: the two MP4s named in the spec; work files under work/dayNN/; QC under work/dayNN/qc/.
Origin: advent-2026 house-style pilot (days 1 and 2), 2026-11-03. Builds on tools/media/promo_kit.py.

  house_style.py render SPEC [16x9|9x16]      render (both formats by default), master audio, mux
  house_style.py sheet  SPEC FMT [STEP]        contact sheet of output frames (no encode)
  house_style.py frames SPEC FMT N...          single output frames as PNG
  house_style.py cuts   SPEC FMT               every frame from -6..+8 around every cut, as sheets
  house_style.py qc     SPEC                   decode, loudness, true peak, click scan, contact sheets
"""
import hashlib
import io
import json
import math
import os
import re
import subprocess
import sys
import tomllib
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
OPENGGF = Path("/home/farrell/code/projects/OpenGGF")
sys.path.insert(0, str(OPENGGF / "tools/media"))
import promo_kit as pk  # noqa: E402
from promo_kit import (BLUE, RED, WHITE, YELLOW, Custom, Edit, Overlay, Shot, arr, back, clamp,  # noqa: E402
                       ease_in, ease_out, paste, read_wav, resample, smooth, stripes, text, write_wav, SR)

import numpy as np  # noqa: E402
from PIL import Image, ImageChops, ImageDraw, ImageFilter  # noqa: E402

# ----------------------------------------------------------------------------------------- look

FONTS = HERE / "fonts"
DISPLAY_I = str(FONTS / "FiraSansExtraCondensed-BlackItalic.ttf")   # the day 10 editorial face
DISPLAY = str(FONTS / "FiraSansExtraCondensed-Black.ttf")
SUB_I = str(FONTS / "FiraSansCondensed-BoldItalic.ttf")
BODY = str(FONTS / "FiraSans-Bold.ttf")
BADGE = "/home/farrell/code/projects/OpenGGF-Campaign/brand/openggf-avatar-circle-1024.png"   # 2026-11-17: the new avatar, circle-cropped (was the engine icon, the blue circle)

INK = (14, 20, 52)            # stroke and plate text (day 10's navy ink)
BG0, BG1 = (9, 14, 46), (14, 24, 74)   # stripe backdrop
PAPER = (232, 236, 248)
LEAN = 0.22                    # every slant: bands, plates, dividers, wipes
REVEAL = 14                    # frames the intro card takes to slide away / the exit card to sweep in


def house_wipe(old, new, f, t0, dur, edit, direction=None):
    """promo_kit's banded chapter wipe, leaning "/" like the italics, stripes and plates."""
    return pk.wipe(old, new, f, t0, dur, edit, direction, colours=(BLUE, YELLOW, RED), lean=-0.42)


pk.TRANSITIONS["hwipe"] = house_wipe


@lru_cache(maxsize=8)
def melt_starts(cols, seed=1993):
    import random
    rnd = random.Random(seed)
    y = [-rnd.randrange(16)]
    for _ in range(cols - 1):
        y.append(max(-15, min(0, y[-1] + rnd.randrange(3) - 1)))
    return y


@lru_cache(maxsize=256)
def melt_offsets(cols, tic):
    """Doom's own screen melt (f_wipe.c): each column waits, then falls faster and faster, in 200ths of the height."""
    out = []
    for y in melt_starts(cols):
        for _ in range(tic):
            y += 1 if y < 0 else (y + 1 if y < 16 else 8) if y < 200 else 0
        out.append(max(0, min(200, y)))
    return np.array(out, np.float32)


def melt(old, new, f, t0, dur, edit, direction=None):
    tics = 46 * (f - t0 + 1) / dur                    # the whole fall in `dur` output frames
    k, u = int(tics), tics - int(tics)
    col = 2 * round(edit.W / 400) if edit.W > edit.H else 12
    cols = math.ceil(edit.W / col)
    fall = (melt_offsets(cols, k) * (1 - u) + melt_offsets(cols, k + 1) * u) * edit.H / 200
    out = new
    for i, d in enumerate(fall):
        d, a, b = int(d), i * col, min(edit.W, (i + 1) * col)
        if d < edit.H:
            out[d:, a:b] = old[:edit.H - d, a:b]
    return out


def card_face(faces, k, t):
    """The game's own status-bar face `faces` = {a, b, box, at, dur}, k output pixels per game pixel, melting a into b."""
    x0, y0, x1, y1 = faces["box"]
    a, b = (np.repeat(np.repeat(np.asarray(Image.open(faces[n]).convert("RGB"), np.float32)[y0:y1, x0:x1], k, 0), k, 1)
            for n in ("a", "b"))
    h, tics = a.shape[0], 46 * clamp((t - faces["at"]) / faces["dur"])
    out, n = b.copy(), math.ceil(a.shape[1] / k)
    lo, hi = melt_offsets(n, int(tics)), melt_offsets(n, int(tics) + 1)
    for i in range(n):
        d = int((lo[i] + (hi[i] - lo[i]) * (tics - int(tics))) * h / 200)
        if d < h:
            out[d:, i * k:(i + 1) * k] = a[:h - d, i * k:(i + 1) * k]
    m = 10
    plate = np.full((h + 2 * m, a.shape[1] + 2 * m, 4), 255, np.float32)
    plate[..., :3] = np.array(YELLOW, np.float32)
    plate[m:-m, m:-m, :3] = out
    return plate


def sweep(old, new, f, t0, dur, edit, direction=None):
    """One leaning divider passing across: the same moment in two looks."""
    xs, ys, _ = edit.grids()
    reach = LEAN * edit.H / 2 + 20
    edge = -reach + (edit.W + 2 * reach) * smooth((f - t0 + 1) / dur) + LEAN * (edit.H / 2 - ys)
    out = np.where((xs < edge)[..., None], new, old)
    rows = np.abs(new - old).max(axis=(1, 2)) > 2     # only where the two pictures differ
    for lo, hi, c in ((-10, -5, INK), (-5, 5, YELLOW), (5, 10, RED)):
        out[(xs >= edge + lo) & (xs < edge + hi) & rows[:, None]] = np.array(c, np.float32)
    return out


pk.TRANSITIONS["melt"], pk.TRANSITIONS["sweep"] = melt, sweep
MOVES = {"wipe": "hwipe", "melt": "melt", "sweep": "sweep"}


@lru_cache(maxsize=4)
def comment_card(portrait):
    """The viewer's comment as a paper card: a plain avatar, the words as written, and the English under them."""
    k = 1.0 if not portrait else 0.98
    q = lambda v: int(round(v * k))
    a, b = text("Podrá correr doom?", BODY, q(74), INK), text("“Will it run Doom?”", SUB_I, q(44), (92, 102, 140))
    h = text("@Redz-f3d", BODY, q(40), BLUE)
    w, hh = max(a.shape[1], b.shape[1]) + q(230), q(252)
    out = np.zeros((hh + q(14), w + q(14), 4), np.float32)
    over(out, arr(pk.rounded(w, hh, q(30), INK)), q(14), q(14))
    over(out, arr(pk.rounded(w, hh, q(30), PAPER)), 0, 0)
    d = q(116)
    im = Image.new("RGBA", (d * 4, d * 4), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)
    dr.ellipse((0, 0, d * 4 - 1, d * 4 - 1), fill=(*BLUE, 255))
    mask = Image.new("L", im.size, 0)
    ImageDraw.Draw(mask).ellipse((0, 0, d * 4 - 1, d * 4 - 1), fill=255)
    who = Image.new("RGBA", im.size, (0, 0, 0, 0))
    dw = ImageDraw.Draw(who)
    dw.ellipse((d * 1.3, d * 0.75, d * 2.7, d * 2.15), fill=(*PAPER, 255))
    dw.ellipse((d * 0.7, d * 2.4, d * 3.3, d * 5), fill=(*PAPER, 255))
    im.paste(who, (0, 0), ImageChops.multiply(mask, who.getchannel("A")))
    over(out, arr(im.resize((d, d), Image.LANCZOS)), q(36), (hh - d) // 2)
    x = q(182)
    over(out, h, x, q(20))
    over(out, a, x, q(68))
    over(out, b, x, q(162))
    return out
CAP_IN, CAP_OUT = 12, 8        # caption entrance / exit frames


@lru_cache(maxsize=2048)
def T(s, size, fill=WHITE, font=DISPLAY_I, stroke=None, shadow=None, tracking=0):
    """Display type: navy stroke and a hard shadow, as on the approved day 10 promo."""
    st = max(3, round(size / 16)) if stroke is None else stroke
    sh = max(4, round(size / 13)) if shadow is None else shadow
    return text(s, font, size, tuple(fill), stroke=st, sfill=INK, shadow=sh, scol=(0, 0, 30, 200), tracking=tracking)


def over(dst, src, x, y, alpha=1.0):
    """Alpha-composite float RGBA src onto float RGBA dst (in place)."""
    x, y = int(round(x)), int(round(y))
    h, w = src.shape[:2]
    x0, y0, x1, y1 = max(0, x), max(0, y), min(dst.shape[1], x + w), min(dst.shape[0], y + h)
    if x0 >= x1 or y0 >= y1:
        return
    s = src[y0 - y:y1 - y, x0 - x:x1 - x]
    d = dst[y0:y1, x0:x1]
    sa = s[..., 3:4] / 255 * alpha
    da = d[..., 3:4] / 255
    oa = sa + da * (1 - sa)
    rgb = (s[..., :3] * sa + d[..., :3] * da * (1 - sa)) / np.maximum(oa, 1e-6)
    d[..., :3] = rgb
    d[..., 3:4] = oa * 255


@lru_cache(maxsize=512)
def slab(w, h, colour, lean=LEAN, alpha=255):
    """A parallelogram plate leaning like the title-card bands, anti-aliased, as float RGBA."""
    off = int(math.ceil(abs(lean) * h))
    ys = np.arange(h, dtype=np.float32)[:, None]
    xs = np.arange(w + off, dtype=np.float32)[None, :] + 0.5
    shift = lean * (h - ys - 0.5) if lean >= 0 else -lean * (ys + 0.5)
    a = np.clip(xs - shift, 0, 1) * np.clip(shift + w - xs, 0, 1)
    out = np.zeros((h, w + off, 4), np.float32)
    out[..., :3] = colour
    out[..., 3] = a * alpha
    return out


@lru_cache(maxsize=256)
def tag_img(label, size):
    """The segment tag: a yellow leaning plate with a red tab, navy display type."""
    t = T(label, size, INK, DISPLAY_I, stroke=0, shadow=0)
    h = int(t.shape[0] * 1.02)
    pad = int(size * 0.42)
    tab = int(size * 0.34)
    w = t.shape[1] + 2 * pad
    out = np.zeros((h, w + tab + int(LEAN * h) + 4, 4), np.float32)
    over(out, slab(tab + 10, h, RED), 0, 0)
    over(out, slab(w, h, YELLOW), tab, 0)
    over(out, t, tab + pad + int(LEAN * h * 0.5), int((h - t.shape[0]) / 2))
    return out


def wrap(s, size, max_w, font=DISPLAY_I, max_lines=3):
    """Fewest lines that fit max_w, with balanced breaks."""
    from itertools import combinations
    words = s.split()
    for n in range(1, min(max_lines, len(words)) + 1):
        best = None
        for cuts in combinations(range(1, len(words)), n - 1):
            idx = (0, *cuts, len(words))
            lines = [" ".join(words[a:b]) for a, b in zip(idx, idx[1:])]
            w = max(T(ln, size, WHITE, font).shape[1] for ln in lines)
            if w <= max_w and (best is None or w < best[0]):
                best = (w, lines)
        if best:
            return best[1]
    raise ValueError(f"text does not fit {max_lines} line(s) of {max_w}px at size {size}: {s!r}")


WORDMARK_SVG = "/home/farrell/code/projects/OpenGGF-Campaign/brand/openggf-wordmark.svg"
WORDMARK = "/home/farrell/code/projects/OpenGGF-Campaign/brand/openggf-wordmark-2400.png"   # still logo, no quills


@lru_cache(maxsize=None)
def wordmark(h):
    """The still OpenGGF wordmark, trimmed to its ink, h pixels tall (exit cards; the badge stays on the title card).
    Rendered from the brand SVG with its own drop shadow and the hollow O's rim crescent turned from navy to INK:
    on the blue band the navy vanishes, and INK matches the shadow on the rest of the card's type."""
    ink = "#%02x%02x%02x" % tuple(int(x) for x in INK)
    svg = open(WORDMARK_SVG).read().replace("#0c32a4", ink)
    png = subprocess.run(["rsvg-convert", "-h", str(h * 4)], input=svg.encode(), capture_output=True, check=True).stdout
    im = Image.open(io.BytesIO(png)).convert("RGBA")
    im = im.crop(im.getbbox())
    im = im.resize((round(im.width * h / im.height), h), Image.LANCZOS)
    return arr(im)


def ink_right(img):
    """Rightmost inked column of a float RGBA image at its middle third."""
    h = img.shape[0]
    cols = np.nonzero((img[h // 3:2 * h // 3, :, 3] > 64).any(axis=0))[0]
    return int(cols[-1]) if len(cols) else img.shape[1]


def ink_left(img):
    """Leftmost inked column of a float RGBA image at its middle third (italic type and logos)."""
    h = img.shape[0]
    cols = np.nonzero((img[h // 3:2 * h // 3, :, 3] > 64).any(axis=0))[0]
    return int(cols[0]) if len(cols) else 0


@lru_cache(maxsize=None)
def badge(size):
    return arr(Image.open(BADGE).convert("RGBA").resize((size, size), Image.LANCZOS))


def advent_grid(day, total, cell, t, today_pop=22, door_glow=None):
    """A 5x5 grid of leaning advent doors numbered 1-25, popping in one per 0.7 frames: past days gold,
    today's door red with a yellow edge (popping last, with a flash), future doors dark blue.
    Pass t=inf for the settled grid. An optional door_glow maps closed door numbers to (colour, opacity)."""
    cols = 5
    rows = math.ceil(total / cols)
    gap = max(6, cell // 7)
    W = cols * cell + (cols - 1) * gap + int(LEAN * cell) + 40
    H = rows * cell + (rows - 1) * gap + 40
    out = np.zeros((H, W, 4), np.float32)
    for k in range(total):
        n = k + 1
        r, c = divmod(k, cols)
        cx, cy = 20 + c * (cell + gap) + cell / 2, 20 + r * (cell + gap) + cell / 2
        appear = k * 0.7
        if t < appear:
            continue
        u = clamp((t - appear) / 6)
        s = 0.5 + 0.5 * back(u, 2.0)
        if n < day:
            fill, edge, num = (204, 158, 34), None, INK
        elif n == day:
            fill, edge, num = RED, YELLOW, WHITE
            ut = (t - today_pop) / 10
            s = 1.0 if ut < 0 or ut >= 1 else 1.0 + 0.45 * (1 - back(clamp(ut), 2.6))
        else:
            fill, edge, num = (26, 40, 104), (70, 92, 170), (130, 148, 205)
        glow = door_glow.get(n) if door_glow and n > day else None
        if glow and len(glow) > 2:
            # A filled door: the closed door turns `colour`, its number dark, with an optional pop (glow[3]).
            colour, opacity = glow[0], glow[1]
            mix = lambda a, b: tuple(round(x + (y - x) * opacity) for x, y in zip(a, b))
            fill, edge, num = mix(fill, colour), mix(edge, PAPER), mix(num, INK)
            s *= 1 + 0.22 * (glow[3] if len(glow) > 3 else 0)
            glow = None
        size = max(6, int(cell * s))
        if edge is None:
            plate = slab(size, size, fill).copy()
        else:
            plate = slab(size, size, edge).copy()
            bw = max(2, size // 14)
            inner = size - 2 * bw
            inset = bw + int(LEAN * bw)
            if glow:
                colour, opacity = glow
                over(plate, slab(size, size, colour), 0, 0, opacity)
            over(plate, slab(inner, inner, fill), inset, bw)
            if glow:
                over(plate, slab(inner, inner, colour), inset, bw, opacity * 0.16)
        lab = T(str(n), max(10, int(size * 0.5)), num, DISPLAY_I, stroke=0, shadow=0)
        over(plate, lab, (plate.shape[1] - lab.shape[1]) / 2, (size - lab.shape[0]) / 2)
        a = clamp(u * 2)
        if n == day and t < today_pop:
            a = 0.0
        over(out, plate, cx - plate.shape[1] / 2, cy - size / 2, a)
        if n == day and 0 <= t - today_pop < 8:
            fl = slab(size, size, WHITE, alpha=int(255 * (1 - (t - today_pop) / 8)))
            over(out, fl, cx - fl.shape[1] / 2, cy - size / 2)
    return out


def backdrop(edit, f):
    return stripes(edit, f, BG0, BG1, width=64, speed=2.0)


def sheet_mask(edit, edge, side="left"):
    """Pixels on one side of a leaning edge at screen x = edge (at mid-height)."""
    xs, ys, _ = edit.grids()
    b = xs - (edge + LEAN * (edit.H / 2 - ys))
    return b >= 0 if side == "right" else b < 0


def band_trail(edit, c, edge, flip=False):
    """Blue/yellow/red bands trailing a moving sheet edge (the house wipe signature)."""
    xs, ys, _ = edit.grids()
    b = xs - (edge + LEAN * (edit.H / 2 - ys))
    if flip:
        b = -b
    for k, col in enumerate((RED, YELLOW, BLUE)):
        m = (b < -k * 26) & (b >= -(k + 1) * 26)
        c[m] = np.array(col, np.float32)


# --------------------------------------------------------------------------------------- sources

class Clip:
    """Frames addressed by number: a video extracted to PNGs named by source frame index, or a PNG
    directory whose file names carry the frame number. scale = image pixels per game pixel."""

    def __init__(self, path, scale, offset=0, label=None):
        self.path, self.scale, self.offset, self.label = Path(path), scale, offset, label
        self.files = {int(re.sub(r"\D", "", p.stem)): p for p in self.path.glob("*.png")}
        if not self.files:
            raise FileNotFoundError(f"no PNG frames in {self.path}")
        self.lo, self.hi = min(self.files), max(self.files)

    def has(self, n):
        return (n + self.offset) in self.files

    @lru_cache(maxsize=48)
    def frame(self, n):
        p = self.files.get(n + self.offset)
        if p is None:
            raise IndexError(f"{self.path.name}: frame {n} (file {n + self.offset}) not extracted")
        return Image.open(p).convert("RGB")

    def native_size(self):
        im = self.frame(self.lo - self.offset)
        return im.width / self.scale, im.height / self.scale


def view(clip, n, cx, cy, nw, nh, ow, oh):
    """A window of nw x nh game pixels centred on (cx, cy), filling ow x oh. When ow = nw * scale the
    crop is 1:1 with the source (no resampling); otherwise nearest-neighbour up, area down."""
    img = clip.frame(n)
    s = clip.scale
    vw, vh = min(nw * s, img.width), min(nh * s, img.height)
    x0 = clamp(round((cx - nw / 2) * s), 0, img.width - vw)
    y0 = clamp(round((cy - nh / 2) * s), 0, img.height - vh)
    # keep the box a hair inside the image: Pillow rejects a box that exceeds it by float error
    eps = 1e-6 if (vw % 1 or vh % 1 or x0 % 1 or y0 % 1) else 0.0
    return arr(resample(img, x0, y0, vw - eps, vh - eps, ow, oh))


# ----------------------------------------------------------------------------------------- spec

def load_spec(path):
    path = Path(path).resolve()
    spec = tomllib.loads(path.read_text())
    spec["_path"] = str(path)
    spec["_dir"] = str(path.parent)
    spec.setdefault("total_days", 25)
    return spec


def resolve(spec, p):
    p = Path(os.path.expanduser(p))
    return p if p.is_absolute() else Path(spec["_dir"]) / p


def day_tag(spec):
    # opt-in (bonus videos, 6 Dec): `file_tag` names an unnumbered video's files instead of dayNN
    return spec.get("file_tag") or f"day{int(spec['day']):02d}"


def work_dir(spec):
    return HERE / "work" / day_tag(spec)


def plan(spec, fps=60):
    """The edit's beat plan: segment frame ranges, the frames each source must supply (including
    transition tails and the intro reveal), and the source-shot guard. Shared by both formats."""
    m = spec["music"]
    beats = pk.Beats(m["bpm"], m.get("first", 0.0), fps)
    bf = beats.bf
    after = spec.get("card_after", 0)                 # the title card follows this many cold-open segments
    k = 0 if spec.get("no_intro") or after else spec.get("intro_beats", 4)
    segs, card = [], (0, 0 if spec.get("no_intro") else bf(spec.get("intro_beats", 4)))
    for i, seg in enumerate(spec["segment"]):
        if after and i == after:
            card = (bf(k), bf(k + spec.get("intro_beats", 4)))
            k += spec.get("intro_beats", 4)
        b0, b1 = k, k + seg["beats"]
        f0, f1 = bf(b0), bf(b1)
        pre = 0 if spec.get("no_intro") else (REVEAL if i == after else 0)
        # a wipe into the next segment keeps this one running for the wipe's length
        nxt = spec["segment"][i + 1] if i + 1 < len(spec["segment"]) else None
        tail = nxt.get("wipe_frames", 16) if nxt is not None and nxt.get("transition", "cut") in MOVES else 0
        segs.append(dict(seg=seg, i=i, f0=f0, f1=f1, pre=pre, tail=tail))
        k = b1
    # opt-in (Door 10 r9, 6 Dec): `frame_plan = true` lays segments end to end by their own `frames` from the intro's
    # end, as work/day17/loop/hs17.py renders them, so this guard checks the film that is rendered (the beat plan
    # would check different ranges). The exit keeps the beat plan's length.
    frame_end = None
    if spec.get("frame_plan"):
        f = 0 if spec.get("no_intro") else bf(spec.get("intro_beats", 4))
        for s in segs:
            s["f0"], s["f1"] = f, f + s["seg"]["frames"]
            f = s["f1"]
        frame_end = f
    # start = "continue": the clip carries on exactly where the previous segment's same clip left off,
    # so a run of segments plays as one unbroken stretch of footage
    for s in segs[1:]:
        prev = segs[s["i"] - 1]
        for c, pc in zip(s["seg"].get("clip", []), prev["seg"].get("clip", [])):
            if c.get("start") == "continue":
                c["start"] = pc["start"] + (prev["f1"] - prev["f0"])
    end_beat = k
    exit_beats = max(spec.get("exit_beats", 5), exit_hold_beats(spec, beats.period))
    total = bf(end_beat + exit_beats)
    intro_end = card[1]
    if frame_end is not None:
        total = frame_end + total - bf(end_beat)
        return dict(beats=beats, segs=segs, intro_end=intro_end, exit_start=frame_end,
                    total=total)
    return dict(beats=beats, segs=segs, card=card, intro_end=intro_end, exit_start=bf(end_beat),
                total=total)


def mutator_insert_groups(segment, beats):
    """Each comparison plays at capture cadence up to the next comparison or cut."""
    groups = segment["seg"].get("mutator_insert", [])
    begins = [extend_frame(beats, segment["f0"], group["beat"]) for group in groups]
    return zip(begins, begins[1:] + [segment["f1"]], groups)


def clip_ranges(spec, p):
    """Source frames needed per source name: [(lo, hi), ...] inclusive."""
    need = {}
    bt = p["beats"].period * 60
    for s in p["segs"]:
        n = s["f1"] - s["f0"]
        kind = s["seg"].get("kind", "single")
        if kind == "guide":
            for c, lo, hi in guide_ranges(p["beats"], s):
                need.setdefault(c["source"], []).append((lo, hi))
            continue
        if kind == "switch" and s["seg"].get("switch"):
            # Door 12 switch: take A up to the end of the sweep, take B from contact on
            contact = extend_frame(p["beats"], 0, s["seg"]["switch"]["contact_beat"])
            ca, cb = s["seg"]["clip"][:2]
            need.setdefault(ca["source"], []).append((ca["start"] - s["pre"],
                                                      ca["start"] + contact + switch_timing(s["seg"]["switch"])[2] - 1))
            need.setdefault(cb["source"], []).append((cb["start"] + contact, cb["start"] + n - 1 + s["tail"]))
            continue
        for k, c in enumerate(s["seg"].get("clip", [])):
            # a triple's panes drop in one beat apart and show nothing before their drop
            lo = c["start"] + int(round(k * bt * c.get("stagger_beats", 1))) if kind == "triple" else c["start"] - s["pre"]
            if cover := s["seg"].get("cover_zoom"):
                lo = c["start"] + cover["open_frame"]
            hi = c["start"] + n - 1 + (0 if s["seg"].get("freeze_tail") else s["tail"])
            need.setdefault(c["source"], []).append((lo, hi))
        for begin, end, group in mutator_insert_groups(s, p["beats"]):
            for clip in group["clip"]:
                start = clip["start"]
                need.setdefault(clip["source"], []).append((start, start + end - begin - 1))
    for flight in extend_flights(p):
        if flight.source:
            need.setdefault(flight.source, []).append(
                (flight.source_start, flight.source_start + flight.contact - flight.launch - 1))
    return need


def guard(spec, p):
    """Every interval a segment shows (including reveal and wipe tails) must lie inside one shot of
    its source, with a margin: the day 1 v1 bug was in/out points straddling a master's own cuts."""
    errs = []
    margin = spec.get("shot_margin", 4)
    for name, ivs in clip_ranges(spec, p).items():
        src = spec["sources"][name]
        shots = src.get("shots")
        if not shots:
            continue
        # opt-in per source (day 11 voices, 5 Dec): `shot_margin` on a raw take whose first frame is its own clean
        # start (no earlier footage, so no cut to straddle), e.g. a screen that speaks on its first tick
        m_src = src.get("shot_margin", margin)
        for lo, hi in ivs:
            if not any(a + m_src <= lo and hi <= b - 1 - margin for a, b in shots):
                errs.append(f"{name}: frames {lo}-{hi} are not inside one clean shot of {shots}")
    # hold rule (DECISIONS, 25 Nov): a captioned scene stays up for 1.5 s to find the picture and the caption, plus
    # its tag and line at 15 characters a second, rounded up to whole beats
    import math
    bt = p["beats"].period
    for s in (p["segs"] if spec.get("hold_rule", True) else []):
        seg = s["seg"]
        text = seg.get("tag", "") + seg.get("line", "")
        if not text:
            continue
        need = 1.5 + len(text) / 15
        last = p["segs"][min(s["i"] + seg.get("caption_span", 1), len(p["segs"])) - 1]   # a spanned caption's real hold
        have = (last["f1"] - s["f0"]) / 60
        if have + 1e-6 < need:
            errs.append(f"hold: {seg.get('tag', '')!r} is {have:.1f} s, its {len(text)} characters need {need:.1f} s "
                        f"({math.ceil(need / bt - 1e-6)} beats)")
    # a guide step's own line (its caveat, under the glimpse or the panel) holds like a caption for its whole step
    # (holds pass, owner rule via lead, 6 Dec): 1.5 s + characters / 15, in whole beats
    for s in (p["segs"] if spec.get("hold_rule", True) else []):
        if s["seg"].get("kind") != "guide":
            continue
        steps = guide_steps(p["beats"], s["seg"])
        ends = steps[1:] + [s["f1"] - s["f0"]]
        for k, (o, a, b) in enumerate(zip(s["seg"]["guide"]["option"], steps, ends)):
            line = o.get("caveat", "")
            name = f"option {k + 1} (censored)" if o.get("censor") else o["name"]   # never print a censored name
            if not line:
                continue
            need = 1.5 + len(line) / 15
            have = (b - a) / 60
            if have + 1e-6 < need:
                errs.append(f"hold: guide step {name!r} is {have:.2f} s, its line's {len(line)} characters need "
                            f"{need:.2f} s ({math.ceil(need / bt - 1e-6)} beats)")
    # a letter card (Door 13 r3) holds like a caption, from the source frame it lands on to the segment's end
    for s in (p["segs"] if spec.get("hold_rule", True) else []):
        lc = s["seg"].get("letter_card")
        if not lc:
            continue
        text = letter_card_text(lc)
        need = 1.5 + len(text) / 15
        have = (s["f1"] - s["f0"] - (lc["at"] - s["seg"]["clip"][0]["start"])) / 60
        if have + 1e-6 < need:
            errs.append(f"hold: letter card {lc['line']!r} is up {have:.2f} s, its {len(text)} characters need "
                        f"{need:.2f} s ({math.ceil(need / bt - 1e-6)} beats)")
    for s in (p["segs"] if spec.get("hold_rule", True) else []):
        ch = (s["seg"].get("switch") or {}).get("changes")
        if not ch:
            continue
        text = ch["title"] + "".join(a + b for a, b in ch["rows"]) + ch.get("more", "") + "KEPT"
        need = 1.5 + len(text) / 15
        have = (s["f1"] - switch_contact(p["beats"], s) - ch.get("at", 16)) / 60
        if have + 1e-6 < need:
            errs.append(f"hold: {s['seg'].get('tag', '')!r} changes panel is up {have:.2f} s, its {len(text)} characters "
                        f"need {need:.2f} s")
    errs += switch_guard(spec, p)
    if errs:
        raise SystemExit("shot guard failed:\n  " + "\n  ".join(errs))


def switch_guard(spec, p):
    """Door 12 switch segments (opt-in): two takes, one setting apart, must share every input. The pad rows of take A
    and take B must match over the whole segment (both takes' frames, aligned by the clips' starts), and when both
    sources declare `pos` (Day12Capture pos.csv) the player's x/y and the camera must match on the contact frame and
    every frame of the sweep, its hold and a close (`switch_timing`; a closing frame compares the camera after
    `cam_dx`, the shift between the two frame widths)."""
    import csv
    errs = []
    def rows(path):
        with open(path) as fh:
            return {int(r["frame"]): r for r in csv.DictReader(fh)}
    for s in p["segs"]:
        seg = s["seg"]
        sw = seg.get("switch")
        if seg.get("kind") != "switch" or not sw:
            continue
        a, b = seg["clip"][:2]
        sa, sb = spec["sources"][a["source"]], spec["sources"][b["source"]]
        n = s["f1"] - s["f0"]
        pa, pb = rows(resolve(spec, sa["state"])), rows(resolve(spec, sb["state"]))
        bad = [k for k in range(-s["pre"], n + s["tail"])
               if (pa.get(a["start"] + k) or {}).get("input") != (pb.get(b["start"] + k) or {}).get("input")
               or (a["start"] + k) not in pa]
        if bad:
            k = bad[0]
            errs.append(f"switch {seg.get('tag', '')!r}: pad rows differ at {len(bad)} frames, first {a['source']} "
                        f"{a['start'] + k} {(pa.get(a['start'] + k) or {}).get('input')} vs {b['source']} {b['start'] + k} "
                        f"{(pb.get(b['start'] + k) or {}).get('input')}")
        if "pos" in sa and "pos" in sb:
            qa, qb = rows(resolve(spec, sa["pos"])), rows(resolve(spec, sb["pos"]))
            contact = extend_frame(p["beats"], 0, sw["contact_beat"])
            dx = sw.get("cam_dx", 0)
            for k in range(contact, contact + switch_timing(sw)[2]):
                ra, rb = qa.get(a["start"] + k, {}), qb.get(b["start"] + k, {})
                got = [(ra.get(f), rb.get(f)) for f in ("x", "y", "cam_y")] + [(ra.get("cam_x"), str(int(rb.get("cam_x") or 0) - dx))]
                if any(u != v or not u for u, v in got):
                    errs.append(f"switch {seg.get('tag', '')!r}: sweep frame {a['start'] + k}/{b['start'] + k} does not "
                                f"match (x, y, cam_y, cam_x: {got})")
                    break
    return errs


# Decoded-frame cache (cache fix, 6 Dec). Version 1 (work/cache/<source name>) was keyed by the spec's source name
# alone, so two sources sharing a name (an s1 and an s3k clip, say) reused each other's frames. Version 2 keys each
# directory on the video's resolved absolute path, size and mtime plus every decode parameter, so a changed or different
# video gets a fresh directory and nothing from version 1 is read. Frame ranges are not part of the key: each PNG is
# named by its source frame index, so ranges only decide which files exist.
FRAME_CACHE = HERE / "work" / "cache-v2"
FRAME_DECODE = ("-fps_mode", "passthrough", "-compression_level", "3")   # the ffmpeg options that shape the PNGs


def frame_cache_dir(spec, name):
    """The cache directory for video source `name`: <name>-<12 hex of sha256(path, size, mtime, decode params)>."""
    video = resolve(spec, spec["sources"][name]["video"]).resolve()
    st = video.stat()
    key = json.dumps({"path": str(video), "size": st.st_size, "mtime_ns": st.st_mtime_ns,
                      "decode": FRAME_DECODE, "select": "between(n,a,b)", "format": "png", "v": 2}, sort_keys=True)
    return FRAME_CACHE / f"{re.sub(r'[^A-Za-z0-9_.-]', '_', name)}-{hashlib.sha256(key.encode()).hexdigest()[:12]}"


def extract(spec, p):
    """Extracts each video source's needed frame ranges to PNGs named by source frame index."""
    for name, ivs in clip_ranges(spec, p).items():
        src = spec["sources"][name]
        if "video" not in src:
            continue
        lo, hi = min(a for a, _ in ivs), max(b for _, b in ivs)
        # merge into one contiguous range per source when gaps are small, else one per interval
        ivs = sorted(ivs)
        merged = []
        for a, b in ivs:
            if merged and a <= merged[-1][1] + 60:
                merged[-1][1] = max(merged[-1][1], b)
            else:
                merged.append([a, b])
        out = frame_cache_dir(spec, name)
        out.mkdir(parents=True, exist_ok=True)
        for a, b in merged:
            have = all((out / f"{n:05d}.png").exists() for n in range(a, b + 1))
            if have:
                continue
            video = resolve(spec, src["video"])
            print(f"extract {name} {a}-{b} from {video.name}", flush=True)
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(video), "-vf",
                            f"select='between(n,{a},{b})'", *FRAME_DECODE, "-start_number", str(a),
                            str(out / "%05d.png")], check=True)


@lru_cache(maxsize=None)
def clips_for(spec_path, fmt=None):
    """Per-format frames (day 12, 5 Dec): `frames_16_9` / `scale_16_9` and `frames_9_16` / `scale_9_16` replace a
    source's `frames` / `scale` in that format, for a take rendered at the format's window size (a display shader's
    1-pixel mask beats against any resample, so the engine draws it on the master's own pixel grid)."""
    spec = load_spec(spec_path)
    out = {}
    key = {"16x9": "16_9", "9x16": "9_16"}.get(fmt)
    for name, src in spec["sources"].items():
        if "video" in src:
            out[name] = Clip(frame_cache_dir(spec, name), src.get("scale", 1), 0, src.get("label"))
        else:
            frames = src.get(f"frames_{key}", src["frames"]) if key else src["frames"]
            scale = src.get(f"scale_{key}", src.get("scale", 1)) if key and f"frames_{key}" in src else src.get("scale", 1)
            out[name] = Clip(resolve(spec, frames), scale, src.get("offset", 0), src.get("label"))
    return out


# --------------------------------------------------------------------------------------- layouts

class Geometry:
    """Where things go in each format. 9:16 keeps text inside y 200-500 (platform UI covers the top
    ~150 px and the bottom ~350 px) and gives footage >= 60% of the height."""

    def __init__(self, fmt):
        self.fmt = fmt
        if fmt == "16x9":
            self.W, self.H = 1920, 1080
        else:
            self.W, self.H = 1080, 1920
            self.panel_y, self.panel_h = 520, 1152       # single footage: 60% of 1920
            self.cmp_y = (436, 1184)                     # two 3x panels (672 each): 70%
            self.tri_y, self.tri_h = 520, 1240           # three stacked strips

# ------------------------------------------------------------------------------------ trace data

MONO = str(FONTS / "DejaVuSansMono-Bold.ttf")
TRACE_FIELDS = [  # name, trace column, engine state column, signed
    ("X POSITION", "player_x", "x", True), ("Y POSITION", "player_y", "y", True),
    ("X SPEED", "player_x_speed", "xvel", True), ("Y SPEED", "player_y_speed", "yvel", True),
    ("GROUND SPEED", "player_g_speed", "gspeed", True), ("RINGS", "rings", "rings", False),
    ("CAMERA X", "camera_x", "cam_x", False), ("CAMERA Y", "camera_y", "cam_y", False)]


@lru_cache(maxsize=4)
def _trace_data(path_native, path_engine, base, eoff, rows):
    import csv as _csv
    import gzip as _gz
    nat = list(_csv.DictReader(_gz.open(path_native, "rt")))
    eng = {int(r["frame"]): r for r in _csv.DictReader(open(path_engine))}
    def s16(v):
        v &= 0xFFFF
        return v - 0x10000 if v >= 0x8000 else v
    def u16(v):
        return v & 0xFFFF
    nv = np.array([[ (s16 if sg else u16)(int(r[tc], 16)) for _n, tc, _e, sg in TRACE_FIELDS] for r in nat])
    ev = np.zeros_like(nv)
    for i in range(len(nat)):
        e = eng.get(i + eoff)
        if e is not None:
            ev[i] = [(s16 if sg else u16)(int(e[ec])) for _n, _t, ec, sg in TRACE_FIELDS]
    lo, hi = 1, min(rows, len(nat) - 1)
    mism = np.any(nv[lo:hi + 1] != ev[lo:hi + 1], axis=1)
    inp = np.array([int(r["input"], 16) for r in nat])
    return nv, ev, np.cumsum(mism), hi - lo + 1, inp


def trace_data(spec):
    """[trace]: native = V5 physics.csv.gz (row r = movie frame base + r), engine = the capture's state.csv
    (engine_offset: its frame for trace row r is r + offset), rows = how many rows the claim covers."""
    tc = spec["trace"]
    nv, ev, cum, checked, inp = _trace_data(str(resolve(spec, tc["native"])), str(resolve(spec, tc["engine"])),
                                       tc["base"], tc.get("engine_offset", 1), tc["rows"])
    col = {name: i for i, (name, *_r) in enumerate(TRACE_FIELDS)}
    def getter(arr, i):
        return lambda row: int(arr[min(max(row, 0), len(arr) - 1), i])
    def screen(arr):
        def at(row):
            r = arr[min(max(row, 0), len(arr) - 1)]
            sx = ((int(r[col["X POSITION"]]) - int(r[col["CAMERA X"]]) + 0x8000) & 0xFFFF) - 0x8000
            sy = ((int(r[col["Y POSITION"]]) - int(r[col["CAMERA Y"]]) + 0x8000) & 0xFFFF) - 0x8000
            return sx, sy
        return at
    xs = col["X POSITION"]
    sl = slice(1, checked + 1)
    return dict(base=tc["base"], checked=checked, raw=(nv, ev, checked),
                values=[[getter(nv, i) for i in range(len(TRACE_FIELDS))], [getter(ev, i) for i in range(len(TRACE_FIELDS))]],
                sonic_screen=[screen(nv), screen(ev)],
                graph=(nv[sl, xs].astype(float), ev[sl, xs].astype(float)), diffs=cum,
                inputs=lambda row: int(inp[min(max(row, 0), len(inp) - 1)]))


# ROM palette fades (s2.asm Pal_FadeFromBlack 3262, Pal_FadeToBlack 3370, Pal_FadeFromWhite 3460,
# Pal_FadeToWhite 3570; S1/S3K share the scheme). Each frame every colour moves ONE channel one step, in a fixed
# order, so a fade is coloured, not a dim: to black removes red, then green, then blue (blue last, so it goes cold);
# from black adds blue, then green, then red. To white raises red, then green, then blue (red leads, so it goes
# hot); from white lowers blue, then green, then red (red last). 21 steps of one 3-bit level ($15 + 1 frames).
ROM_FADE_FRAMES = 22


def rom_fade(img, u, kind):
    """img: float RGB (0-255). u: 0 = untouched, 1 = fully black/white (for from_*: 0 = black/white, 1 = img).
    Steps in the ROM's 21 per-frame increments, each worth one of the 8 levels of a channel."""
    steps = np.floor(np.clip(u, 0, 1) * 21 + 1e-6)
    if kind.startswith("from_"):
        steps = 21 - steps
    budget = np.full(img.shape[:-1], steps * 255 / 7, np.float32)
    out = img.astype(np.float32).copy()
    white = kind.endswith("white")
    # a fade in is the matching fade out run backwards: from black adds blue first, i.e. its frame k is to-black's
    # frame 21 - k (red removed, blue kept); likewise from white keeps red raised longest
    for ch in (0, 1, 2):
        room = (255 - out[..., ch]) if white else out[..., ch]   # how far this channel is from black/white
        take = np.minimum(room, budget)
        out[..., ch] += take if white else -take
        budget -= take
    return out


@lru_cache(maxsize=8)
def _input_log(path):
    """A BizHawk Input Log (P1 Up|Down|Left|Right|Start|A|B|C) as trace-style input bytes, one per row."""
    order = (0, 1, 2, 3, 7, 6, 4, 5)   # log column -> trace bit (0 up 1 down 2 left 3 right 4 B 5 C 6 A 7 Start)
    rows = []
    for line in open(path):
        if line.startswith("|"):
            p1 = line.split("|")[1]
            rows.append(sum(1 << order[i] for i, ch in enumerate(p1[:8]) if ch != "."))
    return rows


def input_log_bits(path):
    rows = _input_log(path)
    return lambda r: rows[r] if 0 <= r < len(rows) else 0


@lru_cache(maxsize=512)
def mono_img(s, size, col):
    from PIL import ImageFont as _IF
    f = _IF.truetype(MONO, size)
    w = int(f.getlength(s)) + 6
    im = Image.new("RGBA", (w, size + 12), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((3, 1), s, font=f, fill=tuple(int(v) for v in col) + (255,))
    return np.asarray(im, np.float32)


@lru_cache(maxsize=None)
def _track(path, source):
    """Per-source-frame object centres {frame: (x, y)} in source pixels, from a JSON {source: {frame: [x, y]}}."""
    return {int(k): tuple(v) for k, v in json.load(open(path))[source].items()}


@lru_cache(maxsize=32)
def _state_rows(path):
    """A GameplayCaptureTool state.csv: {frame: row dict}."""
    import csv
    with open(path) as fh:
        return {int(r["frame"]): r for r in csv.DictReader(fh)}


@lru_cache(maxsize=32)
def _follow_track(path):
    """Per-frame player screen position (x - cam_x, y - cam_y), smoothed over +-20 frames (grid follow_v)."""
    rows = _state_rows(path)
    fs = sorted(rows)
    xs = np.array([int(rows[n]["x"]) - int(rows[n]["cam_x"]) for n in fs], np.float64)
    ys = np.array([int(rows[n]["y"]) - int(rows[n]["cam_y"]) for n in fs], np.float64)
    k = np.ones(41) / 41
    pad = lambda a: np.concatenate([np.full(20, a[0]), a, np.full(20, a[-1])])
    return fs[0], np.convolve(pad(xs), k, "valid"), np.convolve(pad(ys), k, "valid")


def _follow(path, n):
    f0, xs, ys = _follow_track(path)
    i = min(max(n - f0, 0), len(xs) - 1)
    return float(xs[i]), float(ys[i])


def state_input_bits(path):
    """The `input` column of a state.csv (|UDLRSABC|...|, BizHawk log order) as trace-style input bytes."""
    order = (0, 1, 2, 3, 7, 6, 4, 5)
    rows = _state_rows(path)
    def bits(r):
        row = rows.get(r)
        if row is None:
            return 0
        p1 = row["input"].split("|")[1]
        return sum(1 << order[i] for i, ch in enumerate(p1[:8]) if ch != ".")
    return bits


def bracket(c, x, y, w, h, col, alpha=1.0, t=5, L=22):
    """Four corner ticks of a tracking box (float RGB canvas, in place)."""
    col = np.array(col, np.float32)
    x, y, w, h = int(round(x)), int(round(y)), int(round(w)), int(round(h))
    H, W = c.shape[:2]
    def fill(x0, y0, x1, y1):
        x0, x1 = max(0, min(x0, x1)), min(W, max(x0, x1))
        y0, y1 = max(0, min(y0, y1)), min(H, max(y0, y1))
        if x0 < x1 and y0 < y1:
            c[y0:y1, x0:x1] = c[y0:y1, x0:x1] * (1 - alpha) + col * alpha
    for xa, ya, dx, dy in ((x, y, 1, 1), (x + w, y, -1, 1), (x, y + h, 1, -1), (x + w, y + h, -1, -1)):
        fill(xa, ya, xa + dx * L, ya + dy * t)
        fill(xa, ya, xa + dx * t, ya + dy * L)


INPUT_KEYS = [("↑", 0), ("↓", 1), ("←", 2), ("→", 3), ("A", 6), ("B", 4), ("C", 5)]


def input_strip(bits, size):
    """The controller buttons held on one frame: lit yellow plates for pressed, dim for released."""
    key = 1.3 * size
    gap = int(size * 0.32)
    w = int(len(INPUT_KEYS) * (key + gap) + LEAN * key + 8)
    out = np.zeros((int(key) + 4, w, 4), np.float32)
    x = 0
    for name, bit in INPUT_KEYS:
        on = bool(bits >> bit & 1)
        over(out, slab(int(key), int(key), YELLOW if on else (36, 50, 112)), x, 0)
        g = T(name, int(size * 0.9), INK if on else (110, 126, 184), DISPLAY if len(name) == 1 and name.isalpha() else BODY,
              stroke=0, shadow=0)
        over(out, g, x + (key + LEAN * key) / 2 - g.shape[1] / 2, (key - g.shape[0]) / 2 + 1)
        x += int(key) + gap
    return out

BAND_GROUPS = [("POSITION", [0, 1]), ("SPEED", [2, 3, 4]), ("RINGS", [5]), ("CAMERA", [6, 7])]


@lru_cache(maxsize=4)
def _pixelcheck_arrays(native, old, fixed, frame_native, frame_engine, edge_col):
    def rgb(p):
        return np.asarray(Image.open(p).convert("RGB"))
    nat, o, fx = rgb(native), rgb(old), rgb(fixed)
    # level the emulator's (darker) colours onto OpenGGF's: each native colour takes the engine colour it most
    # often sits on in the fixed frame, so the alternation shows position, not brightness
    kn = (nat[..., 0].astype(np.int64) << 16) | (nat[..., 1].astype(np.int64) << 8) | nat[..., 2]
    kf = (fx[..., 0].astype(np.int64) << 16) | (fx[..., 1].astype(np.int64) << 8) | fx[..., 2]
    lev = kn.copy()
    for u in np.unique(kn):
        sel = kn == u
        v, cnt = np.unique(kf[sel], return_counts=True)
        lev[sel] = v[cnt.argmax()]
    levrgb = np.stack([(lev >> 16) & 255, (lev >> 8) & 255, lev & 255], -1).astype(np.uint8)
    # the ruler: the first row in edge_col where the original and the pre-fix build disagree (its top edge)
    col = np.nonzero((levrgb[40:, edge_col] != o[40:, edge_col]).any(axis=1))[0]
    edge = int(col[0]) + 40 + 1 if len(col) else 100
    return levrgb, o, fx, edge


def pixelcheck_data(spec, seg):
    pc = seg["images"]
    lev, old, fix, edge = _pixelcheck_arrays(str(resolve(spec, pc["native"])), str(resolve(spec, pc["old"])),
                                             str(resolve(spec, pc["fixed"])), 0, 0, seg.get("edge_col", 242))
    return {"orig": lev, "old": old, "fixed": fix, "edge": seg.get("edge", edge)}


def pad_glyph(bits, size, lit=None):
    """The Mega Drive controller (controller.py), held buttons in yellow."""
    from controller import mega_drive_pad
    return mega_drive_pad(bits, size, DISPLAY)


# The explainer uses the same beat offsets for visual contact and audio cues.
EXTEND_ACTIONS = {"roms": (3, 4, 5), "mods": (3, 4, 5), "mutators": (3, 5, 7)}


INTERLEAVE_ACTIONS = {
    "roms": (2, 3, 4), "swap_mods": (1, 2, 3), "snap_practice": (0,), "snap_hello": (2,),
    "mods": (1, 2, 3), "mutators": (3, 7),
}

INTERLEAVE_COLOURS = ((144, 183, 255), (255, 213, 93), (252, 144, 133))
INTERLEAVE_MODULES = {
    "swap_mods": (("LEVEL", 0, 0), ("CHARACTER", 1, 1), ("OBJECT", 2, 2)),
    "snap_practice": (("ACT|PRACTICE", 0, 1),),
    "snap_hello": (("HELLO|SCENE", 2, 2),),
    "mods": (("MODES", 0, 0), ("OBJECTS", 1, 1), ("LEVELS", 2, 2)),
}


@dataclass(frozen=True)
class ModFlight:
    label: str
    slot: int
    launch: int
    contact: int
    source: str | None
    source_start: int
    whoosh: bool


def extend_flights(plan):
    """Share absolute flight times between the picture, cue mix and QC."""
    for beat in plan["segs"]:
        seg = beat["seg"]
        config = seg.get("flyin")
        if not config:
            continue
        for i, ((label, _, slot), offset) in enumerate(
                zip(INTERLEAVE_MODULES[seg["phase"]], extend_actions(seg), strict=True)):
            contact = extend_frame(plan["beats"], beat["f0"], offset)
            launch = extend_frame(plan["beats"], beat["f0"], offset - config["lead_beats"])
            yield ModFlight(label, slot, launch, contact, config.get("source"),
                            config.get("start", 0), i == 0 and config.get("whoosh", True))


EXTEND_MOD = (126, 237, 190)
# Bright pastels in the spirit of Hyper Sonic's flashing palette (house colours, not read from the ROM).
HYPER_CYCLE = ((255, 255, 255), (255, 150, 205), (255, 228, 110), (140, 245, 160), (120, 215, 255), (200, 165, 255))
EXTEND_MUTATOR = (255, 170, 99)
JUMP_STANDARD = (113, 142, 213)
JUMP_ACTIVE = (125, 187, 255)


def extend_actions(segment):
    if inserts := segment.get("mutator_insert"):
        return tuple(group["contact_beat"] for group in inserts)
    actions = INTERLEAVE_ACTIONS if segment.get("style") == "interleave" else EXTEND_ACTIONS
    return actions[segment["phase"]]


def extend_frame(beats, start_frame, offset):
    return start_frame + round(offset * beats.period * beats.fps)


def centre_plate(canvas, plate, x, y, opacity=1.0):
    paste(canvas, plate, x - plate.shape[1] / 2, y - plate.shape[0] / 2, opacity)


DOCK_RULE_INSET = 12
DOCK_RULE_HEIGHT = 5


def dock_rule(width, height, y):
    # Match the outer bevel's shear, then use the same inset at both ends.
    return round(10 + LEAN * (height - y - DOCK_RULE_HEIGHT) + DOCK_RULE_INSET), width - 2 * DOCK_RULE_INSET


@lru_cache(maxsize=32)
def extend_engine(width, height):
    """A wordmarked dock, built from the same layered slabs as closed calendar doors."""
    edge = slab(width, height, (87, 112, 211))
    plate = np.zeros((height + 14, edge.shape[1] + 10, 4), np.float32)
    over(plate, slab(width, height, INK), 0, 14)
    over(plate, edge, 10, 0)
    over(plate, slab(width - 12, height - 12, BLUE), 17, 6)
    for y, colour in ((DOCK_RULE_INSET, YELLOW), (height - DOCK_RULE_INSET - DOCK_RULE_HEIGHT, RED)):
        x, span = dock_rule(width, height, y)
        over(plate, slab(span, DOCK_RULE_HEIGHT, colour), x, y)
    logo = wordmark(88)
    over(plate, logo, (plate.shape[1] - logo.shape[1]) / 2, (height - logo.shape[0]) / 2)
    return plate


@lru_cache(maxsize=12)
def extend_tile(label, colour, cartridge):
    """Generic cartridge and expansion-module silhouettes with visible contacts."""
    width, height = 222, 114
    face = slab(width, height, colour)
    tile = np.zeros((height + 31, face.shape[1] + 8, 4), np.float32)
    x = tile.shape[1] // 2
    tab_y, shell_y = (height - 2, 0) if cartridge else (0, 25)
    over(tile, slab(108, 30, INK), x - 57, tab_y)
    for n in (-32, -16, 0, 16, 32):
        over(tile, slab(8, 18, YELLOW), x + n - 4, tab_y + 5)
    over(tile, slab(width, height, INK), 0, shell_y + 6)
    over(tile, face, 8, shell_y)
    over(tile, slab(width - 28, 4, PAPER), 30, shell_y + 11, 0.65)
    lines = label.split("|")
    for i, line in enumerate(lines):
        letters = T(line, 40 if len(lines) == 1 else 34, INK, stroke=0, shadow=0)
        y = shell_y + height / 2 + 35 * (i - (len(lines) - 1) / 2)
        over(tile, letters, x - letters.shape[1] / 2 + 4, y - letters.shape[0] / 2)
    return tile


@lru_cache(maxsize=4)
def extend_controls(width, height, labels=("GRAVITY", "GAME SPEED", "AUDIO SYNC")):
    """The illustrative mutator panel uses pictorial tracks and the house display face."""
    plate = slab(width, height, (89, 113, 205)).copy()
    over(plate, slab(width - 10, height - 10, (26, 40, 104)), 6, 5)
    pitch = height // len(labels)
    for i, label in enumerate(labels):
        y = pitch * (i + 0.5)
        letters = T(label, 46, PAPER, stroke=0, shadow=0)
        over(plate, letters, round(50 + LEAN * (height - y)), y - letters.shape[0] / 2)
        if i < len(labels) - 1:
            over(plate, slab(width - 80, 3, (70, 92, 170)), 40 + LEAN * (height - pitch * (i + 1)), pitch * (i + 1))
    return plate


def extend_flash(canvas, x, y, since, colour=YELLOW):
    """A brief three-part glint follows a seated connector or control."""
    opacity = clamp(1 - since / 10) if since >= 0 else 0
    if opacity:
        for dx, dy in ((-32, 4), (0, -7), (32, 4)):
            centre_plate(canvas, slab(14, 9, colour), x + dx, y + dy, opacity)


def antialiased_plate(width, height, layers):
    """Rasterize rounded surfaces with subpixel coverage at their final size."""
    aa = 4
    plate = Image.new("RGBA", (width * aa, height * aa))
    draw = ImageDraw.Draw(plate)
    for (left, top, right, bottom), radius, colour in layers:
        draw.rounded_rectangle((left * aa, top * aa, right * aa - 1, bottom * aa - 1),
                               radius=radius * aa, fill=colour + (255,))
    return arr(plate.resize((width, height), Image.Resampling.LANCZOS))


@lru_cache(maxsize=64)
def extend_label_plate(label, colour, size, scale=1):
    letters = T(label, round(size * scale), INK, DISPLAY, stroke=0, shadow=0, tracking=round(scale))
    height = round((size + 3) * scale)
    width = letters.shape[1] + round(36 * scale)
    plate = antialiased_plate(width, height, [((0, 0, width, height), height / 2, colour)])
    over(plate, letters, (width - letters.shape[1]) / 2, (height - letters.shape[0]) / 2)
    return plate


CART_BODY_WIDTH = 222
CART_BODY_HEIGHT = 132
CART_SEAT_Y = 127
CART_SEAT_WIDTH = 170
# Curved shoulders lead into the reduced-width lower edge.
CART_SHELL = (
    "M 18 2 H 204 Q 220 2 220 18 V 94 Q 220 103 210 107 "
    "L 204 111 Q 201 114 193 114 H 29 Q 21 114 18 111 "
    "L 12 107 Q 2 103 2 94 V 18 Q 2 2 18 2 Z"
)


def cart_mix(a, b, proportion):
    return tuple(round(x + (y - x) * proportion) for x, y in zip(a, b))


def cart_hex(rgb):
    return "#%02x%02x%02x" % tuple(rgb)


@lru_cache(maxsize=12)
def lockon_cartridge(label, colour, scale):
    """Charcoal cartridge study, with the house shear pivoting at the seating edge."""
    lines = label.split("|")
    plastic = (53, 59, 74)
    rim = cart_mix(plastic, PAPER, 0.32)
    shade = cart_mix(plastic, INK, 0.48)
    well = cart_mix(plastic, INK, 0.74)
    grip = cart_mix(plastic, INK, 0.39)
    offset = LEAN * CART_SEAT_Y
    view_width = CART_BODY_WIDTH + math.ceil(offset) + 4

    # Shear the shell and bevels. Draw the label separately to preserve the
    # display face's own italic angle.
    ribs = "".join(
        f'<rect x="16" y="{y + 1.8}" width="190" height="2" rx="1" fill="{cart_hex(rim)}"/>'
        f'<rect x="16" y="{y}" width="190" height="2.3" rx="1" fill="{cart_hex(well)}"/>'
        for y in (13, 19, 25)
    )
    svg = f"""
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {view_width} {CART_BODY_HEIGHT}">
  <g transform="matrix(1 0 {-LEAN} 1 {2 + offset} 0)" stroke-linejoin="round">
    <rect x="26" y="97" width="{CART_SEAT_WIDTH}" height="30" rx="4"
          fill="{cart_hex(shade)}" stroke="{cart_hex(INK)}" stroke-width="2"/>
    <path d="M 34 120 H 188" stroke="{cart_hex(rim)}" stroke-width="2"/>
    <path d="{CART_SHELL}" transform="translate(0 3)" fill="{cart_hex(INK)}"
          stroke="{cart_hex(INK)}" stroke-width="2"/>
    <path d="{CART_SHELL}" fill="{cart_hex(plastic)}" stroke="{cart_hex(rim)}" stroke-width="2"/>
    <rect x="9" y="8" width="204" height="23" rx="8" fill="{cart_hex(grip)}"/>
    {ribs}
    <rect x="19" y="36" width="184" height="64" rx="7" fill="{cart_hex(rim)}"/>
    <rect x="19" y="34" width="184" height="64" rx="7" fill="{cart_hex(well)}"/>
    <rect x="23" y="39" width="176" height="55" rx="4" fill="{cart_hex(colour)}"/>
    <path d="M 26 41 H 196" stroke="{cart_hex(cart_mix(colour, PAPER, 0.42))}" stroke-width="1.7"/>
  </g>
</svg>
"""
    rendered = subprocess.run(
        ["rsvg-convert", "-w", str(round(view_width * scale)),
         "-h", str(round(CART_BODY_HEIGHT * scale))],
        input=svg.encode(), capture_output=True, check=True,
    )
    tile = arr(Image.open(io.BytesIO(rendered.stdout)).convert("RGBA"))
    for i, line in enumerate(lines):
        size = 39 if len(lines) == 1 else 27
        y = 67 + 23 * (i - (len(lines) - 1) / 2)
        x = CART_BODY_WIDTH / 2 + 2 + LEAN * (CART_SEAT_Y - y)
        letters = T(line, round(size * scale), INK, stroke=0, shadow=0)
        # Centre on the actual ink, including the italic bearings.
        ink = Image.fromarray(letters[..., 3].astype(np.uint8)).getbbox()
        left, top, right, bottom = ink
        over(tile, letters, x * scale - (left + right) / 2, y * scale - (top + bottom) / 2)
    return tile


@lru_cache(maxsize=48)
def lockon_card(label, colour, badge, scale):
    if not badge:
        tile = Image.fromarray(extend_tile(label, colour, False)[25:].astype(np.uint8))
        return arr(tile.resize((round(tile.width * scale), round(tile.height * scale)),
                               Image.Resampling.LANCZOS))

    width, height = round(254 * scale), round(144 * scale)
    inset = round(3 * scale)
    face_bottom = height - 2 * inset
    tile = antialiased_plate(width, height, [
        ((0, inset, width, height), round(16 * scale), INK),
        ((inset, 0, width - inset, face_bottom), round(13 * scale), colour),
        ((2 * inset, inset, width - 2 * inset, face_bottom - inset), round(10 * scale), (25, 63, 64)),
    ])
    plate = extend_label_plate("MOD", colour, 38, scale)
    over(tile, plate, (width - plate.shape[1]) / 2, 10 * scale)
    if label:
        lines = label.split("|")
        for i, line in enumerate(lines):
            letters = T(line, round((52 if len(lines) == 1 else 48) * scale), PAPER, stroke=0, shadow=0)
            if label == "CHARACTER" and letters.shape[1] > round(230 * scale):
                fitted_size = int(52 * scale * (230 * scale) / letters.shape[1])
                letters = T(line, fitted_size, PAPER, stroke=0, shadow=0)
            y = (96 + (i - (len(lines) - 1) / 2) * 38) * scale
            over(tile, letters, (width - letters.shape[1]) / 2, y - letters.shape[0] / 2)
    return tile


def flight_pose(flight, frame, x, edge, scale, canvas_width, canvas_height):
    u = clamp((frame - flight.launch) / (flight.contact - flight.launch))
    arc = math.sin(math.pi * u)
    target_y = edge - 2 + round(144 * scale) / 2
    if flight.source:
        direction = -1 if flight.slot == 1 else 1
        offscreen = 127 * scale + 16
        start_x = -offscreen if direction < 0 else canvas_width + offscreen
        # Fast entry, a bank across the open underside of the dock, then rise into the keyway.
        travel = 0.78 * (1 - (1 - u) ** 2.25) + 0.22 * u ** 3
        px = start_x + (x - start_x) * travel - direction * 55 * arc
        py = target_y + (1 - u) ** 3 * 115 + arc * (95 if canvas_width > canvas_height else 162)
        angle = direction * arc * (15 - 23 * u)
    else:
        direction = -1 if flight.slot == 0 else 1
        px = x + direction * 86 * arc
        py = target_y + (canvas_height + 130 - target_y) * (1 - (0.70 * ease_out(u) + 0.30 * u ** 3))
        angle = direction * arc * 11
    return px, py, angle, u


def draw_mod_flight(canvas, flight, frame, clip, x, edge, scale):
    height, width = canvas.shape[:2]
    px, py, angle, u = flight_pose(flight, frame, x, edge, scale, width, height)
    # Offset the streaks beyond the trailing edge so the card doesn't bury them.
    trail_alpha = clamp(u * 7) * (0.55 + 0.45 * clamp((1 - u) * 5))
    trail_direction = -1 if flight.slot == 1 else 1
    for lag, opacity, size in ((8, 0.40, 44), (5, 0.55, 64), (2, 0.74, 82)):
        if frame - lag >= flight.launch:
            tx, ty, _, _ = flight_pose(flight, frame - lag, x, edge, scale, width, height)
            if clip:
                tx += trail_direction * (104 * scale + lag * 3)
                ty += (lag - 5) * 8
            else:
                ty += 57 * scale + lag * 5
            centre_plate(canvas, slab(size, 4, EXTEND_MOD), tx, ty, opacity * trail_alpha)

    # Close the live window at a uniform scale before the label resolves.
    fold = smooth(clamp((u - 0.75) / 0.15)) if clip else 1
    tile = lockon_card(flight.label if fold == 1 else "", EXTEND_MOD, True, scale)
    if clip and fold < 1:
        tile = tile.copy()
        img = clip.frame(flight.source_start + frame - flight.launch)
        max_w, max_h = round(224 * scale), round(79 * scale)
        ratio = min(max_w / img.width, max_h / img.height)
        ratio *= 1 - 0.92 * fold
        img = arr(img.resize((max(1, round(img.width * ratio)), max(1, round(img.height * ratio))),
                             Image.Resampling.LANCZOS))
        iy = round(94 * scale - img.shape[0] / 2)
        ix = (tile.shape[1] - img.shape[1]) // 2
        over(tile, slab(img.shape[1] + 6, img.shape[0] + 6, INK, lean=0), ix - 3, iy - 3)
        tile[iy:iy + img.shape[0], ix:ix + img.shape[1], :3] = img
    elif clip and u < 0.98:
        blank = lockon_card("", EXTEND_MOD, True, scale)
        fade = smooth(clamp((u - 0.90) / 0.08))
        tile = blank + (tile - blank) * fade
    if abs(angle) > 0.1:
        tile = arr(Image.fromarray(tile.astype(np.uint8)).rotate(
            angle, Image.Resampling.BICUBIC, expand=True))
    centre_plate(canvas, tile, px, py)


LOCKON_RECOIL_FRAMES = 8


def lockon_recoil(since):
    """Outward displacement in output pixels after the key hits the stop."""
    return round(float(np.interp(since, (-1, 0, 1, 3, 6, LOCKON_RECOIL_FRAMES), (0, 0, 1, 3, 1, 0))))


def dock_shake(since):
    return round(float(np.interp(since, (-1, 0, 2, 4, 6, 8), (0, 0, 3, -2, 1, 0))))


def draw_mod_eject(canvas, label, slot, x, edge, scale, elapsed, duration):
    """Release the intact card from the socket and spin it out of frame."""
    if elapsed >= duration:
        return
    tile = lockon_card(label, EXTEND_MOD, True, scale)
    direction = slot - 1
    seat = edge - 2 + tile.shape[0] / 2

    def path(age):
        u = age / duration
        return (x + direction * (150 * u + 110 * u ** 2),
                seat + 132 * u + (canvas.shape[0] + tile.shape[0] - seat) * u ** 2)

    px, py = path(elapsed)
    for lag, width, alpha in ((6, 35, 0.35), (4, 54, 0.48), (2, 78, 0.62)):
        if elapsed >= lag:
            tx, ty = path(elapsed - lag)
            centre_plate(canvas, slab(width, 5, EXTEND_MOD), tx - direction * 32, ty - 58 * scale,
                         alpha * (1 - elapsed / duration))

    u = elapsed / duration
    angle = (direction or 0.6) * (18 * u + 29 * u ** 2)
    if elapsed:
        tile = arr(Image.fromarray(tile.astype(np.uint8)).rotate(
            angle, Image.Resampling.BICUBIC, expand=True))
    centre_plate(canvas, tile, px, py)


def snap_burst(canvas, x, y, since, colour, scale, inner=None):
    """Short lateral impact streaks at the keyway, clear of the label and caption.

    `inner` is the distance from x to where the streaks start; by default it clears a cartridge's keyway. A lone
    mod card passes its own half-width so the streaks fly out from its edges instead of crossing its border."""
    if not 0 <= since < 8:
        return
    u = since / 8
    for direction in (-1, 1):
        for lane, length in ((-1, 44), (0, 68), (1, 36)):
            start = 66 * scale if inner is None else inner + length * scale / 2   # centre each streak past the edge
            px = x + direction * (start + (36 + 8 * lane) * u)
            py = y + lane * (10 + 18 * u)
            tint = PAPER if lane == 0 else colour
            centre_plate(canvas, slab(round(length * scale * (1 - 0.55 * u)), 5, tint),
                         px, py, (1 - u) ** 1.3)


LOCKON_TRAVEL_FRAMES = 6
LOCKON_SETTLE_FRAMES = 6


def lockon_impact(since):
    """Decay the socket flash after contact."""
    if not 0 <= since < LOCKON_SETTLE_FRAMES:
        return 0
    return (1 - since / LOCKON_SETTLE_FRAMES) ** 2


def lockon_lip(canvas, x, y, width, colour, impact, lean):
    """The near lip hides the end of the plug and lights up on contact."""
    centre_plate(canvas, slab(width, 7, INK, lean=lean), x, y)
    strip = tuple(round(c * 0.68) for c in colour)
    centre_plate(canvas, slab(width - 12, 3, strip, lean=lean), x, y)
    centre_plate(canvas, slab(width - 12, 5, colour, lean=lean), x, y, impact)
    centre_plate(canvas, slab(width - 24, 2, PAPER, lean=lean), x, y, impact * 0.75)


def draw_lockon(canvas, label, colour, x, edge, scale, since, cartridge, badge, label_fade=0):
    """Anchor both the card and the socket to the plug's seating edge."""
    impact = lockon_impact(since)
    depth = round(15 * scale)
    gap = round(62 * (1 - clamp(1 + since / LOCKON_TRAVEL_FRAMES) ** 2)) + lockon_recoil(since)
    opacity = smooth(clamp((since + 15) / 8))
    if not opacity:
        return
    if cartridge:
        width = round((CART_SEAT_WIDTH + 10) * scale)
        lip_y = edge + depth - 4
        # The cartridge shears left as y increases. At each row the recess
        # follows that same shear back from the foot, including during recoil.
        x_at_rim = x + LEAN * (lip_y - (edge + depth / 2))
        centre_plate(canvas, slab(width, depth, (87, 112, 211)), x_at_rim, edge + depth / 2, opacity)
        centre_plate(canvas, slab(width - 8, depth - 3, INK), x_at_rim, edge + depth / 2, opacity)
        tile = lockon_cartridge(label, colour, scale)
        foot_y = CART_SEAT_Y * tile.shape[0] / CART_BODY_HEIGHT
        seat_offset = (CART_BODY_WIDTH / 2 + 2) * scale
        if -LOCKON_TRAVEL_FRAMES <= since < 0:
            for side in (-1, 1):
                centre_plate(canvas, slab(4, 32, colour, lean=0),
                             x + side * (CART_BODY_WIDTH / 2 + 9) * scale,
                             lip_y - foot_y - gap - 16, opacity * 0.72)
        paste(canvas, tile, x - seat_offset, lip_y + 2 - foot_y - gap, opacity)
        if since >= 0:
            lockon_lip(canvas, x, lip_y, width - 2, colour, impact, LEAN)
    else:
        width = round(106 * scale)
        lip_y = edge - depth + 5
        # Extend the recess over the red rule. The same bezel that holds the
        # key masks the rule, even on the smaller portrait dock.
        rim_depth = max(depth, 14 + DOCK_RULE_INSET + DOCK_RULE_HEIGHT + 2)
        centre_plate(canvas, slab(width, rim_depth, (87, 112, 211), lean=0), x, edge - rim_depth / 2, opacity)
        centre_plate(canvas, slab(width - 8, rim_depth - 3, INK, lean=0), x, edge - (rim_depth - 3) / 2, opacity)
        card_y = edge + gap - 2
        key_h = depth - 5
        centre_plate(canvas, slab(round(88 * scale), key_h, INK, lean=0), x, card_y - key_h / 2, opacity)
        tile = lockon_card(label, colour, badge, scale)
        if label_fade:
            blank = lockon_card("", colour, badge, scale)
            tile = tile + (blank - tile) * label_fade
        paste(canvas, tile, x - tile.shape[1] / 2, card_y, opacity)
        if since >= 0:
            lockon_lip(canvas, x, lip_y, width - 2, colour, impact, 0)


def lockon_pulse(canvas, x, y, left, width, colour, since):
    """Send a short pulse along the dock's trim from the point of contact."""
    if not 0 <= since < LOCKON_SETTLE_FRAMES:
        return
    for direction in (-1, 1):
        lead = round(x) + direction * (52 + since * 40)
        lo = max(left, lead - 48)
        hi = min(left + width, lead + 48)
        if lo < hi:
            opacity = 1 - since / LOCKON_SETTLE_FRAMES
            paste(canvas, slab(hi - lo, DOCK_RULE_HEIGHT, colour), lo, y, opacity)


@lru_cache(maxsize=8)
def extend_dot(radius, colour):
    dot = Image.new("RGBA", (radius * 2 + 1, radius * 2 + 1))
    ImageDraw.Draw(dot).ellipse((0, 0, radius * 2, radius * 2), fill=colour + (255,))
    return arr(dot)


def interleave_arc(canvas, x, y, t, lowered, opacity, magnification=1):
    """Trace two jumps with equal take-off speed and different downward acceleration."""
    gravity = 0.5 if lowered else 1.0
    launch = 5 if not lowered else 78
    age = max(0, t - launch)
    impulse = 3.55
    acceleration = 0.21 * gravity
    flight = 2 * impulse / acceleration
    samples = np.linspace(0, flight, round(30 * magnification) + 1)
    radius = round(3 * math.sqrt(magnification))
    dx = 2.95 * magnification
    if lowered:                                     # show the first jump underneath the longer second one
        for tick in np.linspace(0, impulse / 0.105, round(16 * magnification) + 1):
            centre_plate(canvas, extend_dot(radius, JUMP_STANDARD), x + dx * tick,
                         y + magnification * (-impulse * tick + 0.105 * tick ** 2), opacity)
    for tick in samples[samples <= age]:
        centre_plate(canvas, extend_dot(radius, JUMP_ACTIVE), x + dx * tick,
                     y + magnification * (-impulse * tick + 0.5 * acceleration * tick ** 2), opacity)
    tick = min(age, flight)
    centre_plate(canvas, extend_dot(round(9 * math.sqrt(magnification)), YELLOW), x + dx * tick,
                 y + magnification * (-impulse * tick + 0.5 * acceleration * tick ** 2), opacity)


@lru_cache(maxsize=4)
def interleave_mutator_panel(portrait, detached=False):
    """Draw the slider menu, with space for the legacy inset when requested."""
    rows = (156, 292) if portrait or detached else (205, 370)
    if detached:
        width, height = (906, 360) if portrait else (840, 360)
    else:
        width, height = (906, 748) if portrait else (1570, 500)
    plate = slab(width, height, EXTEND_MUTATOR, lean=0).copy()
    over(plate, slab(width - 8, height - 8, (26, 40, 104), lean=0), 4, 4)
    over(plate, slab(width, 86, EXTEND_MUTATOR, lean=0), 0, 0)
    header = T("MUTATORS", 64, INK, DISPLAY, stroke=0, shadow=0, tracking=2)
    over(plate, header, (width - header.shape[1]) / 2, (86 - header.shape[0]) / 2)
    for label, y in zip(("GRAVITY", "GAME SPEED"), rows):
        letters = T(label, 58, PAPER, stroke=0, shadow=0)
        over(plate, letters, 53 if portrait or detached else 75, y - letters.shape[0] / 2)
    if detached:
        over(plate, slab(width - 104, 3, (70, 92, 170), lean=0), 52, 224)
    elif portrait:
        over(plate, slab(width - 104, 3, (70, 92, 170), lean=0), 52, 368)
    else:
        over(plate, slab(3, height - 155, (70, 92, 170), lean=0), 864, 119)
    return plate


LETTER_CARD = {"16x9": (124, 50), "9x16": (104, 46)}   # line size, name size


@lru_cache(maxsize=8)
def letter_card_parts(fmt, line, head, bw, bh):
    """Door 13 r3 letter card in the intro card's language: a blue panel (the title band) with a yellow rule, a red tab
    dropping from its top and a leaning yellow strip carrying the writer's name; the line in the display face."""
    size, head_size = LETTER_CARD[fmt]
    body = np.zeros((bh, bw, 4), np.float32)
    body[..., :3] = BLUE
    body[..., 3] = 255
    body[:, :10, :3] = YELLOW                  # the yellow rule on its left edge
    body[:6, :, :3] = INK
    body[-6:, :, :3] = INK
    over(body, slab(int(bw * 0.06), bh, (36, 70, 170), lean=LEAN), int(bw * 0.80), 0)   # a deeper band, the S2 bands
    tw = int(bw * 0.07)
    tab = np.zeros((int(bh * 0.62), tw, 4), np.float32)
    tab[..., :3] = RED
    tab[..., 3] = 255
    tab[:, -int(tw * 0.18):, :3] = (150, 12, 20)
    sh = int(bh * 0.19)
    name = T(head, head_size, INK, DISPLAY_I, stroke=0, shadow=0, tracking=6) if head else None
    sw = int(bw * 0.52)
    strip = slab(sw, sh, YELLOW)
    if name is not None:
        over(strip, name, sw - name.shape[1] - int(bw * 0.05), (sh - name.shape[0]) / 2 + 2)
    lines = [T(ln, size, WHITE) for ln in wrap(line, size, int(bw * 0.78), max_lines=2)]
    return body, strip, tab, lines


def letter_card_text(lc):
    """The characters the hold rule counts on a letter card: the writer's name and the line."""
    return lc.get("head", "") + lc["line"]


@lru_cache(maxsize=2)
def mutator_insert_panel(portrait):
    width, height = (992, 274) if portrait else (1368, 234)
    header_height = 66
    plate = slab(width, height, EXTEND_MUTATOR, lean=0).copy()
    over(plate, slab(width - 8, height - header_height - 4, (26, 40, 104), lean=0), 4, header_height)
    title = T("MUTATORS", 51, INK, DISPLAY, stroke=0, shadow=0, tracking=2)
    over(plate, title, (width - title.shape[1]) / 2, (header_height - title.shape[0]) / 2)
    over(plate, slab(width - 48, 2, (70, 92, 170), lean=0), 24, (height + header_height) / 2)
    return plate


@lru_cache(maxsize=8)
def captured_pad_inputs(path):
    import csv
    with path.open(newline="") as source:
        return {int(row["frame"]): int(row["p1_held_hex"], 16) for row in csv.DictReader(source)}


@lru_cache(maxsize=8)
def speed_icon(path, scale=2):
    with Image.open(path) as image:
        size = round(scale * image.width), round(scale * image.height)
        return arr(image.convert("RGBA").resize(size, Image.Resampling.NEAREST))


@lru_cache(maxsize=2)
def gravity_effect_arrow(portrait):
    """Lead from the gravity track to the frameless jump illustration."""
    if portrait:
        plate = Image.new("RGBA", (235, 289))
        path = [(122, 8), (233, 8), (233, 278), (90, 278)]
        tip = [(90, 269), (75, 278), (90, 287)]
    else:
        plate = Image.new("RGBA", (150, 20))
        path = [(0, 10), (134, 10)]
        tip = [(134, 1), (149, 10), (134, 19)]
    draw = ImageDraw.Draw(plate)
    draw.line(path, fill=JUMP_ACTIVE, width=4)
    draw.polygon(tip, fill=JUMP_ACTIVE)
    return arr(plate)


# ---------------------------------------------------------------------------- switch plates (Door 12, 5 Dec)
# Opt-in `kind = "switch"` (days without it are unchanged). One real menu row per option, the "switch plate", sits
# with the picture. A segment with a `switch` table shows take A (clip 0) until `contact_beat`, then the chip flips
# and a leaning divider sweeps the picture left to right to take B (clip 1) in `sweep` frames (SWITCH_SWEEP): two
# recordings of the same inputs, one setting apart (guard() proves the inputs match and, with `pos` CSVs, that player
# and camera match on every sweep frame). `hold = N` (review pass) stops the divider at `split` (0.5) for N frames with
# `labels = [before, after]` on the two halves, then finishes the sweep; `loupe = {x, y, zoom}` magnifies the native
# point (x, y) through the sweep (no x: where the held divider crosses row y). `close = [x0, x1]` instead closes the frame to those native columns (16:9 to 4:3),
# after a `hold` that brackets them. At `dock_beat` the flipped switch docks into the YOURS rail under its short `rail`
# label: in 16:9 a chip in one row; in 9:16 (`rail_dir = "rows"`) the plate itself sits in the lower band at its slot
# and collapses into a full-width menu row, so the stack builds like a menu. A `kind = "switch"` segment without a
# `switch` table shows clip 0 alone, framed the same way.

SWITCH_SWEEP = 8
SWITCH_COLOURS = {"THIS GAME ONLY": (255, 213, 93), "ALL GAMES": (144, 183, 255), "DISPLAY SHADER": (200, 165, 255),
                  "MUTATOR LAB": (255, 170, 99), "SETUP GUIDE": (126, 237, 190)}
SWITCH_NAVY, SWITCH_DIM, SWITCH_RULE = (26, 40, 104), (44, 60, 136), (70, 92, 170)
SWITCH_GEO = {   # picture top and scale; plate (x, y, w, h); rail origin and direction; chip sizes
    "16x9": dict(pic_y=296, scale=4, plate=(964, 20, 916, 150), header=44, header_size=34, row_size=50,
                 chip_size=42, rail=(60, 205), rail_dir="h", rail_h=70, rail_size=40, rail_gap=14, label_size=50,
                 state_size=38, loupe_r=170),
    # 9:16: the picture right under the caption; the lower band holds the active plate at its slot and the rows
    "9x16": dict(pic_y=490, scale=2.7, close_fill=True, plate=(60, 1250, 960, 132), header=44, header_size=32,
                 row_size=46, chip_size=42, rail=(60, 1250), rail_dir="rows", rail_h=60, rail_size=34, rail_gap=6,
                 row_name_size=36, label_size=34, state_size=32, loupe_r=120),
}


def switch_geo(spec, fmt):
    g = dict(SWITCH_GEO[fmt])
    g.update(spec.get(f"switch_geo_{fmt.replace('x', '_')}", {}))
    return g


def switch_timing(sw):
    """Frames from contact: the sweep (or close) length, the hold, and the whole span guard() checks."""
    sweep, hold = sw.get("sweep", SWITCH_SWEEP), sw.get("hold", 0)
    span = (hold + sweep) if sw.get("close") else (sweep if not hold else 2 * sweep + hold)
    return sweep, hold, span


def switch_contact(beats, s):
    """Output frame of a switch segment's contact (the chip flips, the sweep starts)."""
    return extend_frame(beats, s["f0"], s["seg"]["switch"]["contact_beat"])


def switch_dock(beats, s):
    dock = s["seg"]["switch"].get("dock_beat")
    return None if dock is None else extend_frame(beats, s["f0"], dock)


@lru_cache(maxsize=64)
def switch_chip(value, colour, size, lit):
    """A value chip: a leaning slab, lit = the scope colour with ink type, else dim navy with paper type."""
    letters = T(value, size, INK if lit else PAPER, DISPLAY, stroke=0, shadow=0)
    h = round(size * 1.34)
    w = letters.shape[1] + round(size * 0.9)
    plate = slab(w, h, colour if lit else SWITCH_DIM).copy()
    over(plate, letters, (plate.shape[1] - letters.shape[1]) / 2, (h - letters.shape[0]) / 2 + 1)
    return plate


@lru_cache(maxsize=16)
def switch_arrow(size, colour, left):
    """The menu's change arrows (the engine draws a small triangle either side of a changeable value)."""
    im = Image.new("RGBA", (size, size))
    d = ImageDraw.Draw(im)
    pts = [(size * 0.8, size * 0.1), (size * 0.15, size * 0.5), (size * 0.8, size * 0.9)] if left else \
        [(size * 0.2, size * 0.1), (size * 0.85, size * 0.5), (size * 0.2, size * 0.9)]
    d.polygon(pts, fill=tuple(colour) + (255,))
    return arr(im)


@lru_cache(maxsize=16)
def switch_plate_body(scope, row, w, h, header, header_size, row_size, section, room=10 ** 6):
    """The plate without its chip: a scope-coloured header band (the real scope badge) over one navy row."""
    colour = SWITCH_COLOURS[scope]
    plate = slab(w, h, colour, lean=0).copy()
    over(plate, slab(w - 8, h - header - 4, SWITCH_NAVY, lean=0), 4, header)
    badge = T(scope, header_size, INK, DISPLAY, stroke=0, shadow=0, tracking=2)
    over(plate, badge, 24, (header - badge.shape[0]) / 2 + 1)
    x = 28
    mid = header + (h - header) / 2
    if section:   # a section heading the row sits under (Mutator Lab: HOMING ATTACK > Mode)
        sec = T(section, round(row_size * 0.62), colour, DISPLAY, stroke=0, shadow=0, tracking=1)
        over(plate, sec, x, mid - sec.shape[0] / 2)
        x += sec.shape[1] + 14
        over(plate, slab(4, round(row_size * 0.7), SWITCH_RULE, lean=0), x, mid - row_size * 0.35)
        x += 18
    name = T(row, row_size, PAPER, DISPLAY, stroke=0, shadow=0)
    while x + name.shape[1] > 28 + room and row_size > 24:    # a long row name steps down until the chip has room
        row_size -= 2
        name = T(row, row_size, PAPER, DISPLAY, stroke=0, shadow=0)
    over(plate, name, x, mid - name.shape[0] / 2)
    return plate


@lru_cache(maxsize=16)
def switch_row(scope, row, section, label, w, h, name_size, chip_size):
    """A docked switch in the 9:16 menu stack: one full-width navy row, the scope colour as its edge, the row's
    real name and its short lit value."""
    colour = SWITCH_COLOURS[scope]
    plate = slab(w, h, SWITCH_NAVY, lean=0).copy()
    over(plate, slab(12, h, colour, lean=0), 0, 0)
    chip = switch_chip(label, colour, chip_size, True)
    room = w - chip.shape[1] - 60
    x, mid = 32, h / 2
    if section:
        sec = T(section, round(name_size * 0.66), colour, DISPLAY, stroke=0, shadow=0, tracking=1)
        over(plate, sec, x, mid - sec.shape[0] / 2)
        x += sec.shape[1] + 12
        over(plate, slab(3, round(name_size * 0.7), SWITCH_RULE, lean=0), x, mid - name_size * 0.35)
        x += 14
    size = name_size
    name = T(row, size, PAPER, DISPLAY, stroke=0, shadow=0)
    while x + name.shape[1] > room and size > 20:
        size -= 2
        name = T(row, size, PAPER, DISPLAY, stroke=0, shadow=0)
    over(plate, name, x, mid - name.shape[0] / 2)
    over(plate, chip, w - chip.shape[1] - 20, (h - chip.shape[0]) / 2)
    return plate


def switch_loupe(img, cx, cy, r, zoom):
    """A round magnifier centred on output point (cx, cy) of the picture, drawn in place: what is under it, `zoom`
    times larger (nearest neighbour, so the pixels and a shader's mask read as they are), in a yellow ring."""
    h, w = img.shape[:2]
    s = r / zoom
    x0, y0 = int(round(cx - s)), int(round(cy - s))
    n = int(round(2 * s))
    src = np.zeros((n, n, 3), np.float32)
    sx0, sy0, sx1, sy1 = max(0, x0), max(0, y0), min(w, x0 + n), min(h, y0 + n)
    if sx1 <= sx0 or sy1 <= sy0:
        return
    src[sy0 - y0:sy1 - y0, sx0 - x0:sx1 - x0] = img[sy0:sy1, sx0:sx1, :3]
    idx = (np.arange(2 * r) * n // (2 * r)).clip(0, n - 1)
    mag = src[idx][:, idx]
    yy, xx = np.mgrid[0:2 * r, 0:2 * r]
    d = np.hypot(xx - r + 0.5, yy - r + 0.5)
    ox, oy = int(round(cx - r)), int(round(cy - r))
    for (lo, hi, col) in ((0, r - 9, None), (r - 9, r - 3, YELLOW), (r - 3, r + 1, INK)):
        m = (d >= lo) & (d < hi)
        ys, xs = np.nonzero(m)
        ty, tx = ys + oy, xs + ox
        ok = (ty >= 0) & (ty < h) & (tx >= 0) & (tx < w)
        img[ty[ok], tx[ok], :3] = mag[ys[ok], xs[ok]] if col is None else np.array(col, np.float32)


class SwitchRail(Overlay):
    """Every switch plate in the film and the YOURS rail they dock into (opt-in, Door 12)."""

    def __init__(self, f0, f1, spec, geo, plan_):
        super().__init__(f0, f1)
        self.spec, self.fmt = spec, geo.fmt
        self.g = switch_geo(spec, geo.fmt)
        self.rows = self.g["rail_dir"] == "rows"
        self.beats = plan_["beats"]
        self.exit = plan_["exit_start"] - REVEAL
        self.guide = next((s["f0"] for s in plan_["segs"] if s["seg"].get("kind") == "guide"), None)
        self.plates = []
        for s in plan_["segs"]:
            sw = s["seg"].get("switch")
            if not sw:
                continue
            delay = s["seg"].get("wipe_frames", 16) if s["seg"].get("transition") == "wipe" else 0
            self.plates.append(dict(sw=sw, enter=s["f0"] + delay + 2, contact=switch_contact(self.beats, s),
                                    dock=switch_dock(self.beats, s), f1=s["f1"]))
        self.pulses = []
        for s in plan_["segs"]:
            for b in s["seg"].get("rail_pulse_beats", []):
                self.pulses.append(extend_frame(self.beats, s["f0"], b))
        # rail slots, in docking order
        g = self.g
        self.slots = []
        x, y = g["rail"]
        self.label = T("YOURS", g["label_size"], YELLOW, DISPLAY_I, stroke=0, shadow=0, tracking=1)
        if g["rail_dir"] == "h":
            x += self.label.shape[1] + 18
        for p in self.plates:
            if p["dock"] is None:
                p["slot_y"] = y
                continue
            sw = p["sw"]
            label = sw.get("rail", sw["chip"])
            if self.rows:
                chip = switch_row(sw["scope"], sw["row"], sw.get("section", ""), label, g["plate"][2], g["rail_h"],
                                  g["row_name_size"], g["rail_size"])
            else:
                chip = switch_chip(label, SWITCH_COLOURS[sw["scope"]], g["rail_size"], True)
            p["slot_y"] = y
            self.slots.append((p, x, y, chip))
            if g["rail_dir"] == "h":
                x += chip.shape[1] + g["rail_gap"]
            else:
                y += g["rail_h"] + g["rail_gap"]

    def _plate_xy(self, p, f):
        px, py, pw, ph = self.g["plate"]
        if self.rows:
            py = p["slot_y"]
        u = (f - p["enter"]) / 14
        dx = (1 - ease_out(clamp(u))) * 160
        return px + dx, py, clamp(u * 1.6)

    def _chip_pos(self, p, chip, px, py):
        g = self.g
        _, _, pw, ph = g["plate"]
        mid = py + g["header"] + (ph - g["header"]) / 2
        return px + pw - 34 - chip.shape[1] / 2 - 26, mid

    def draw(self, c, f, edit):
        g = self.g
        a_rail = clamp((f - self.f0) / 12) * clamp((self.exit - f) / 10)
        if self.rows and self.guide is not None:   # 9:16: the setup guide panel takes the lower band
            a_rail *= clamp((self.guide - f) / 8)
        rx, ry = g["rail"]
        if self.rows:
            paste(c, self.label, rx, ry - self.label.shape[0] - 8, a_rail)
        else:
            paste(c, self.label, rx, ry + (g["rail_h"] - self.label.shape[0]) / 2 - 2, a_rail)
        # the docked switches: chips in a row (16:9), or menu rows that replace their plate (9:16)
        for k, (p, x, y, chip) in enumerate(self.slots):
            done = p["dock"] + (10 if self.rows else 16)
            since = min([f - q - 3 * k for q in self.pulses if f - q - 3 * k >= 0] + [99])
            colour = SWITCH_COLOURS[p["sw"]["scope"]]
            if self.rows:
                if f < p["dock"]:
                    continue
                u = smooth(clamp((f - p["dock"]) / 10))
                paste(c, chip, x, y + (1 - u) * 24, a_rail * u)
                if f >= done:
                    cx = x + chip.shape[1] - 20 - 60
                    extend_flash(c, cx, y - 4, since, colour)
                    extend_flash(c, cx, y - 4, f - done, colour)
                continue
            if f < done:
                hole = slab(chip.shape[1] - round(LEAN * chip.shape[0]), chip.shape[0], SWITCH_DIM, alpha=110)
                paste(c, hole, x, y + (g["rail_h"] - chip.shape[0]) / 2, a_rail)
                continue
            pop = 1 + 0.18 * math.sin(math.pi * clamp((f - done) / 8)) if f < done + 8 else 1
            img = chip if pop == 1 else pk.scaled(chip, pop)
            cy = y + g["rail_h"] / 2
            paste(c, img, x + chip.shape[1] / 2 - img.shape[1] / 2, cy - img.shape[0] / 2, a_rail)
            extend_flash(c, x + chip.shape[1] / 2, cy - chip.shape[0] / 2 - 10, since, colour)
        # a switch that declares `changes` (Stock): KEPT stamps slam onto every card already docked, one after another
        for p in self.plates:
            ch = p["sw"].get("changes")
            if not ch or f < p["contact"]:
                continue
            colour = SWITCH_COLOURS[p["sw"]["scope"]]
            k = 0
            for (q, x, y, chip) in self.slots:
                if q is p or q["dock"] is None or q["dock"] >= p["contact"]:
                    continue
                since = f - (p["contact"] + ch.get("kept_at", 6) + 5 * k)
                k += 1
                if since < 0:
                    continue
                stamp = kept_stamp(26 if self.rows else 20, colour)
                u = clamp(since / 5)
                img = pk.scaled(stamp, 1 + 0.8 * (1 - ease_out(u)))
                if self.rows:
                    sw_ = q["sw"]
                    cw = switch_chip(sw_.get("rail", sw_["chip"]), SWITCH_COLOURS[sw_["scope"]], g["rail_size"], True).shape[1]
                    cx, cy = x + chip.shape[1] - 20 - cw - 16 - stamp.shape[1] / 2, y + g["rail_h"] / 2
                else:
                    cx, cy = x + chip.shape[1] / 2, y + g["rail_h"] / 2 + chip.shape[0] / 2 + 4
                paste(c, img, cx - img.shape[1] / 2, cy - img.shape[0] / 2, a_rail * smooth(u))
                if since < 10:
                    extend_flash(c, cx, cy - stamp.shape[0] / 2 - 8, since, colour)
        # the plates
        for p in self.plates:
            sw = p["sw"]
            end = self.exit if p["dock"] is None else p["dock"] + (10 if self.rows else 16)
            if not p["enter"] <= f < end:
                continue
            colour = SWITCH_COLOURS[sw["scope"]]
            px, py, a = self._plate_xy(p, f)
            pw, ph = g["plate"][2], g["plate"][3]
            widest = max(switch_chip(v, colour, g["chip_size"], True).shape[1] for v in (sw["before"], sw["after"]))
            room = pw - 28 - widest - 2 * round(g["chip_size"] * 0.5) - 90
            body = switch_plate_body(sw["scope"], sw["row"], pw, ph, g["header"], g["header_size"], g["row_size"],
                                     sw.get("section", ""), room)
            leaving = 0.0 if p["dock"] is None else clamp((f - p["dock"]) / 10)
            if p["dock"] is None:
                a *= clamp((self.exit - f) / 10)
            if self.rows:
                a *= 1 - smooth(leaving)     # the plate collapses into its row, which fades up in place
                paste(c, body, px, py, a)
            else:
                paste(c, body, px + 40 * smooth(leaving), py, a * (1 - smooth(leaving)))
            since = f - p["contact"]
            lit = since >= 4
            chip = switch_chip(sw["after"] if lit else sw["before"], colour, g["chip_size"], lit)
            cx, cy = self._chip_pos(p, chip, px, py)
            # the flip: the old value folds shut, the new one opens (8 frames)
            fold = abs(clamp((since + 0) / 8) * 2 - 1) if 0 <= since < 8 else 1.0
            if p["dock"] is not None and f >= p["dock"] and not self.rows:
                # the lit chip shrinks into its rail slot
                slot = next(sl for sl in self.slots if sl[0] is p)
                _, sx, sy, small = slot
                u = smooth(clamp((f - p["dock"]) / 16))
                scale = 1 + (small.shape[0] / chip.shape[0] - 1) * u
                tx, ty = sx + small.shape[1] / 2, sy + g["rail_h"] / 2
                cx, cy = cx + (tx - cx) * u, cy + (ty - cy) * u - 60 * math.sin(math.pi * u)
                # the plate's value cross-fades into the short rail label as it flies (the rail never shows a long
                # value name such as crt-easymode-halation)
                x_ = smooth(clamp(u * 3))
                img = pk.scaled(chip, scale)
                paste(c, img, cx - img.shape[1] / 2, cy - img.shape[0] / 2, a * (1 - x_))
                img = pk.scaled(small, chip.shape[0] / small.shape[0] * scale)
                paste(c, img, cx - img.shape[1] / 2, cy - img.shape[0] / 2, a * x_)
                continue
            if fold < 1:
                h = max(1, round(chip.shape[0] * fold))
                img = arr(Image.fromarray(chip.astype(np.uint8), "RGBA").resize((chip.shape[1], h), Image.BILINEAR))
            else:
                img = chip
            for left in (True, False):
                tri = switch_arrow(round(g["chip_size"] * 0.5), colour if lit else PAPER, left)
                ax = cx - chip.shape[1] / 2 - tri.shape[1] - 6 if left else cx + chip.shape[1] / 2 + 2
                paste(c, tri, ax, cy - tri.shape[0] / 2, a)
            paste(c, img, cx - img.shape[1] / 2, cy - img.shape[0] / 2, a)
            extend_flash(c, cx, cy - chip.shape[0] / 2 - 14, since - 4, colour)
        # what the switch wrote: a panel in the pillar the close leaves (16:9) or under the stack (9:16), rows one by
        # one, up until the segment's end
        for p in self.plates:
            ch = p["sw"].get("changes")
            if not ch:
                continue
            t0 = p["contact"] + ch.get("at", 16)
            if not t0 <= f < p["f1"]:
                continue
            colour = SWITCH_COLOURS[p["sw"]["scope"]]
            cg = CHANGES_GEO[self.fmt]
            plate, rows, more = changes_panel(self.fmt, ch["title"], tuple(tuple(r) for r in ch["rows"]),
                                              ch.get("more", ""), colour)
            bx, by, _ = cg["box"]
            since = f - t0
            u = ease_out(clamp((since + 1) / 8))
            a = clamp((since + 1) / 6) * clamp((self.exit - f) / 10)
            ox, oy = (40 * (1 - u), 0) if not self.rows else (0, 30 * (1 - u))
            paste(c, plate, bx + ox, by + oy, a)
            for k, lay in enumerate(rows):
                sk = since - 6 - 4 * k
                if sk < 0:
                    continue
                ry = by + oy + cg["header"] + k * cg["row_h"]
                paste(c, lay, bx + ox + 24 * (1 - smooth(clamp(sk / 6))), ry, a * smooth(clamp((sk + 1) / 5)))
                if k == 0:
                    extend_flash(c, bx + ox + plate.shape[1] - 50, ry + 10, sk, colour)
            sm = since - 6 - 4 * len(rows)
            if more is not None and sm >= 0:
                paste(c, more, bx + ox + 22, by + oy + cg["header"] + len(rows) * cg["row_h"] + 4,
                      a * smooth(clamp((sm + 1) / 5)))


# --------------------------------------------------------------------------- setup guide beat (Door 12, 6 Dec)
# Opt-in `kind = "guide"` (days without it are unchanged). A designed panel in the Door 7 mutator_insert style (flat
# slab, coloured header with navy title, navy body) mocks up one real menu screen: `guide.title`, one row per
# `guide.option` ({name, note, tag?, caveat?, label}) and `guide.footer`. Every `step_beats` the highlight steps down
# one row and clip i (the option's glimpse: `crop = [x0, y0, x1, y1]` native, default the film's crop) plays from its
# `start` beside the panel (16:9) or above it (9:16), its source frame advancing from the step. Option i with no
# footage leaves the glimpse box showing its note (`clip` index -1). The pad overlay follows the glimpse on screen.
GUIDE_GEO = {
    "16x9": dict(panel=(60, 300, 940), header=74, title_size=46, name_size=52, note_size=31, tag_size=26, row_h=134,
                 footer_size=29, box=(1060, 300), k=2, label_h=58, label_size=38, caveat_size=29, caveat_w=800),
    "9x16": dict(panel=(60, 1080, 960), header=52, title_size=36, name_size=36, note_size=25, tag_size=22, row_h=94,
                 footer_size=24, box=(60, 490), k=2.4, label_h=0, label_size=30, caveat_size=30, caveat_w=940),
}
GUIDE_NAVY, GUIDE_RULE, GUIDE_NOTE, GUIDE_MUTED = (26, 40, 104), (70, 92, 170), (196, 204, 226), (150, 162, 200)


def guide_steps(beats, seg):
    """Frame offsets (from the segment start) at which the highlight lands on each option. An option's own `beats`
    (holds pass, 6 Dec) sets how long its step lasts; otherwise `step_beats`."""
    gd = seg["guide"]
    out, b = [], gd.get("first_beat", 0)
    for o in gd["option"]:
        out.append(extend_frame(beats, 0, b))
        b += o.get("beats", gd["step_beats"])
    return out


def guide_ranges(beats, s):
    """(clip, first source frame, last source frame) for each option that has footage."""
    seg = s["seg"]
    steps = guide_steps(beats, seg)
    ends = steps[1:] + [s["f1"] - s["f0"] + s["tail"]]
    out = []
    for i, (a, b) in enumerate(zip(steps, ends)):
        k = seg["guide"]["option"][i].get("clip", i)
        if k >= 0:
            c = seg["clip"][k]
            out.append((c, c["start"], c["start"] + b - a - 1))
    return out


@lru_cache(maxsize=4)
def guide_panel(fmt, title, options, footer, colour):
    """The static panel: header, rows (name, note, optional tag) and footer. options: ((name, note, tag), ...)."""
    g = GUIDE_GEO[fmt]
    x, y, w = g["panel"]
    rows_h = g["row_h"] * len(options)
    foot = T(footer, g["footer_size"], GUIDE_MUTED, BODY, stroke=0, shadow=0)
    h = g["header"] + rows_h + foot.shape[0] + 30
    plate = slab(w, h, colour, lean=0).copy()
    over(plate, slab(w - 8, h - g["header"] - 4, GUIDE_NAVY, lean=0), 4, g["header"])
    t = T(title, g["title_size"], INK, DISPLAY, stroke=0, shadow=0, tracking=2)
    over(plate, t, (w - t.shape[1]) / 2, (g["header"] - t.shape[0]) / 2)
    for i in range(1, len(options)):
        over(plate, slab(w - 48, 2, GUIDE_RULE, lean=0), 24, g["header"] + i * g["row_h"])
    over(plate, foot, 28, g["header"] + rows_h + 12)
    return plate


@lru_cache(maxsize=64)
def guide_row(fmt, name, note, tag, lit, colour):
    """One option row's type, lit (navy on the guide colour) or not (paper on navy), as a transparent layer."""
    g = GUIDE_GEO[fmt]
    w, h = g["panel"][2] - 8, g["row_h"] - 6
    out = np.zeros((h, w, 4), np.float32)
    if lit:
        over(out, slab(w, h, colour, lean=0), 0, 0)
    n = T(name, g["name_size"], INK if lit else PAPER, DISPLAY, stroke=0, shadow=0)
    d = T(note, g["note_size"], (40, 52, 96) if lit else GUIDE_NOTE, BODY, stroke=0, shadow=0)
    gap = -2 if fmt == "9x16" else 6
    top = (h - n.shape[0] - d.shape[0] - gap) / 2
    x0 = 58 if fmt == "16x9" else 46
    if lit:
        arrow = switch_arrow(round(g["name_size"] * 0.42), INK, False)
        over(out, arrow, 18, top + n.shape[0] / 2 - arrow.shape[0] / 2)
    over(out, n, x0, top)
    over(out, d, x0 + 2, top + n.shape[0] + gap)
    if tag:
        tg = T(tag, g["tag_size"], INK, DISPLAY, stroke=0, shadow=0, tracking=1)
        pad = 10
        plate = slab(tg.shape[1] + 2 * pad, tg.shape[0] + 6, YELLOW if not lit else PAPER, lean=0).copy()
        over(plate, tg, pad, 3)
        over(out, plate, w - plate.shape[1] - 22, top + n.shape[0] / 2 - plate.shape[0] / 2)
    return out


def guide_row_boxes(fmt, name, note):
    """Where guide_row puts an option's name and note: [(x, y, w, h), (x, y, w, h)] in row coordinates."""
    g = GUIDE_GEO[fmt]
    h = g["row_h"] - 6
    n = T(name, g["name_size"], PAPER, DISPLAY, stroke=0, shadow=0)
    d = T(note, g["note_size"], GUIDE_NOTE, BODY, stroke=0, shadow=0)
    gap = -2 if fmt == "9x16" else 6
    top = (h - n.shape[0] - d.shape[0] - gap) / 2
    x0 = 58 if fmt == "16x9" else 46
    return [(x0, top, n.shape[1], n.shape[0]), (x0 + 2, top + n.shape[0] + gap, d.shape[1], d.shape[0])]


def mosaic(a, b, ox=0, oy=0):
    """Censor mosaic in place: every b x b block of float image `a` (H x W x C) becomes its mean colour. The grid
    starts at (-ox, -oy), so moving the offset re-rolls the blocks (the shimmer) without changing their size."""
    b = max(2, int(b))
    h, w = a.shape[:2]
    if h == 0 or w == 0:
        return
    py, px = int(oy) % b, int(ox) % b
    p = np.pad(a, ((py, (-(h + py)) % b), (px, (-(w + px)) % b), (0, 0)), mode="edge")
    H, W = p.shape[:2]
    m = p.reshape(H // b, b, W // b, b, -1).mean(axis=(1, 3))
    a[...] = np.repeat(np.repeat(m, b, 0), b, 1)[py:py + h, px:px + w]


def censor_rect(canvas, x, y, w, h, b, seed, pad=None, bounds=None):
    """Mosaic a canvas rectangle (grown by `pad`, default half a block, but kept inside `bounds` (x0, y0, x1, y1))
    with block size b; `seed` re-rolls the grid."""
    pad = b // 2 if pad is None else pad
    bx0, by0, bx1, by1 = bounds or (0, 0, canvas.shape[1], canvas.shape[0])
    x0, y0 = max(0, int(bx0), int(x - pad)), max(0, int(by0), int(y - pad))
    x1 = min(canvas.shape[1], int(bx1), int(math.ceil(x + w + pad)))
    y1 = min(canvas.shape[0], int(by1), int(math.ceil(y + h + pad)))
    if x1 > x0 and y1 > y0:
        mosaic(canvas[y0:y1, x0:x1], b, (seed * 7) % b, (seed * 3) % b)


def censor_seed(f, age=None, landing=12):
    """The mosaic's grid offset: re-rolls every 5 frames, every frame for `landing` frames after the highlight lands."""
    return f if age is not None and 0 <= age < landing else f // 5


# Stock's changes and the kept cards (Door 12 mystery pass, 6 Dec; opt-in `switch.changes`): as a switch lands,
# every card already in the YOURS rail gets a KEPT stamp, and a panel lists what the switch actually wrote.
@lru_cache(maxsize=8)
def kept_stamp(size, colour):
    """A small KEPT stamp: a ticked, slightly turned plate in the given colour with ink type."""
    t = T("KEPT", size, INK, DISPLAY, stroke=0, shadow=0, tracking=1)
    tick_w = round(size * 0.9)
    pad = round(size * 0.4)
    w, h = tick_w + t.shape[1] + 3 * pad, round(size * 1.3)
    plate = slab(w, h, colour, lean=0).copy()
    im = Image.new("RGBA", (tick_w, h))
    d = ImageDraw.Draw(im)
    s = tick_w
    d.line([(s * 0.12, h * 0.52), (s * 0.4, h * 0.78), (s * 0.92, h * 0.2)], fill=INK + (255,), width=max(3, size // 6))
    over(plate, arr(im), pad, 0)
    over(plate, t, pad * 2 + tick_w, (h - t.shape[0]) / 2 + 1)
    img = Image.fromarray(np.clip(plate, 0, 255).astype(np.uint8), "RGBA").rotate(6, Image.BICUBIC, expand=True)
    return arr(img)


CHANGES_GEO = {
    # 16:9: the right pillar the 4:3 close leaves (x 1600..1920), a label line over each value; 9:16: under the stack
    "16x9": dict(box=(1618, 312, 284), header=46, title_size=30, label_size=26, value_size=34, row_h=82, more_size=24,
                 two_line=True),
    "9x16": dict(box=(60, 1608, 960), header=50, title_size=34, label_size=34, value_size=38, row_h=58, more_size=28,
                 two_line=False),
}


@lru_cache(maxsize=4)
def changes_panel(fmt, title, rows, more, colour):
    """The panel's frame (header and navy body sized for every row) and one transparent layer per row."""
    g = CHANGES_GEO[fmt]
    _, _, w = g["box"]
    more_img = T(more, g["more_size"], GUIDE_MUTED, BODY, stroke=0, shadow=0) if more else None
    h = g["header"] + g["row_h"] * len(rows) + (more_img.shape[0] + 14 if more else 0) + 10
    plate = slab(w, h, colour, lean=0).copy()
    over(plate, slab(w - 8, h - g["header"] - 4, GUIDE_NAVY, lean=0), 4, g["header"])
    t = T(title, g["title_size"], INK, DISPLAY, stroke=0, shadow=0, tracking=2)
    over(plate, t, 18, (g["header"] - t.shape[0]) / 2 + 1)
    layers = []
    for k, (label, value) in enumerate(rows):
        lay = np.zeros((g["row_h"], w, 4), np.float32)
        lab = T(label, g["label_size"], PAPER, BODY, stroke=0, shadow=0)
        val = T(value, g["value_size"], colour, DISPLAY, stroke=0, shadow=0)
        if g["two_line"]:
            top = (g["row_h"] - lab.shape[0] - val.shape[0] + 2) / 2
            over(lay, lab, 20, top)
            over(lay, val, 20, top + lab.shape[0] - 2)
        else:
            over(lay, lab, 26, (g["row_h"] - lab.shape[0]) / 2)
            over(lay, val, w - val.shape[1] - 28, (g["row_h"] - val.shape[0]) / 2)
        if k:
            over(lay, slab(w - 36, 2, GUIDE_RULE, lean=0), 18, 0)
        layers.append(lay)
    return plate, tuple(layers), more_img


class Seg(Shot):
    """One timeline segment in either format: kind = single | triple | compare."""

    def __init__(self, s, clips, geo, spec, flights=(), inserts=()):
        seg = s["seg"]
        trans = MOVES.get(seg.get("transition", "cut"))
        super().__init__(s["f0"] - s["pre"], s["f1"], trans, seg.get("wipe_frames", 16) if trans else 0)
        self.nominal = s["f0"]
        self.seg, self.geo, self.spec = seg, geo, spec
        self.spec_beats = pk.Beats(spec["music"]["bpm"], spec["music"].get("first", 0.0), 60)
        self.cl = [(clips[c["source"]], c) for c in seg.get("clip", [])]
        self.mutator_inserts = [
            (begin, end, [
                (clips[c["source"]], c, captured_pad_inputs(resolve(spec, spec["sources"][c["source"]]["input"])))
                for c in group["clip"]
            ])
            for begin, end, group in inserts
        ]
        self.flights = [(flight, clips[flight.source] if flight.source else None) for flight in flights
                        if flight.launch < s["f1"] and flight.contact > s["f0"]]

    def src(self, c, f):
        d = f - self.nominal
        fz = self.seg.get("freeze")                  # photo finish: hold source frame `at` for `frames`
        if fz:
            fa = fz["at"] - self.cl[0][1]["start"]
            if fa <= d < fa + fz["frames"]:
                d = fa
            elif d >= fa + fz["frames"]:
                d -= fz["frames"]
        if self.seg.get("freeze_tail"):              # the last picture holds while the next shot melts in, as Doom's does
            d = min(d, self.f1 - 1 - self.nominal)
        return c["start"] + d

    def frozen(self, f):
        """0..1 progress through the freeze, or None outside it."""
        fz = self.seg.get("freeze")
        if not fz:
            return None
        u = f - self.nominal - (fz["at"] - self.cl[0][1]["start"])
        return u / fz["frames"] if 0 <= u < fz["frames"] else None

    def image(self, f, edit):
        kind = self.seg.get("kind", "single")
        if kind == "advent_teaser":
            return self._advent_teaser(f, edit)
        if kind == "extend_explainer":
            if self.seg.get("style") == "interleave":
                return self._extend_interleave(f, edit)
            return self._extend_explainer(f, edit)
        canvas = getattr(self, f"_{kind}_{self.geo.fmt.replace('x', '_')}")(f, edit)
        if self.seg.get("letter_card") and not os.environ.get("HS_NO_CAPTIONS"):
            self._letter_card(canvas, f, edit)
        if cm := self.seg.get("comment"):
            card = comment_card(self.geo.fmt == "9x16")
            u = (min(f, self.f1 - 1) - self.nominal - cm.get("from", 8)) / 12
            if u > 0:
                k = 0.4 + 0.6 * back(clamp(u), 1.8)
                im = pk.scaled(card, k) if u < 1 else card
                x, y = cm[f"pos_{self.geo.fmt.replace('x', '_')}"]
                paste(canvas, im, x - im.shape[1] / 2, y - im.shape[0] / 2, clamp(u * 4))
        if self.seg.get("time_cut") and 0 <= f - self.nominal < extend_frame(edit.beats, 0, 1):
            self._time_cut(canvas, f, edit)
        return canvas

    def _letter_card(self, canvas, f, edit):
        # Door 13 r3 (opt-in): a designed card over the native text box from source frame `at`, drawn inside the
        # segment's own picture so it also rides the outgoing frames under a wipe (the native text never shows)
        lc = self.seg["letter_card"]
        age = self.src(self.cl[0][1], f) - lc["at"]
        if age < 0:
            return
        key = self.geo.fmt.replace("x", "_")
        bx, by, bw, bh = lc[f"box_{key}"]
        body, strip, tab, lines = letter_card_parts(self.geo.fmt, lc["line"], lc.get("head", ""), bw, bh)
        # the panel sweeps in from the left like the intro band (whole by age 12)
        x = bx - (1 - ease_out((age + 2) / 12)) * (bx + bw + 80)
        paste(canvas, body, x, by)
        u = (age - 2) / 13                       # red tab drops from the top edge
        if u > 0:
            th = int(tab.shape[0] * ease_out(u))
            if th > 0:
                paste(canvas, tab[tab.shape[0] - th:], x + bw * 0.06, by)
        u = (age - 3) / 12                       # yellow strip with the writer's name slides in from the right
        if u > 0:
            sx = x + bw - strip.shape[1] + (1 - ease_out(u)) * (strip.shape[1] + 60)
            paste(canvas, strip, sx, by + bh - strip.shape[0] - bh * 0.08)
        gap = LETTER_CARD[self.geo.fmt][0] * 0.92
        top = by + bh * 0.40 - gap * len(lines) / 2 - lines[0].shape[0] / 2
        for k, im in enumerate(lines):           # the line rises in, a caption's entrance
            u = (age - 6 - 3 * k) / CAP_IN
            if u > 0:
                paste(canvas, im, x + bw * 0.14 + (bw * 0.80 - im.shape[1]) / 2, top + k * gap + (1 - ease_out(u)) * 50,
                      clamp(u * 2))

    def _time_cut(self, canvas, f, edit):
        # A one-beat sweep on the picture frame marks the jump forward in the act.
        clip = self.cl[0][1]
        if self.geo.fmt == "9x16":
            x, y, width = 0, clip["win_y"] - 10, edit.W
        else:
            width = int(320 * clip.get("frame_scale", 4))
            x, y = (edit.W - width) // 2, clip.get("frame_y", 184) - 8
        u = (f - self.nominal) / extend_frame(edit.beats, 0, 1)
        lead = x + round(width * ease_out(u))
        canvas[y:y + 8, max(x, lead - 215):lead] = RED
        canvas[y:y + 8, max(x, lead - 104):lead] = PAPER

    def _advent_teaser(self, f, edit):
        """Set the closed rows glowing on successive beats, then accent launch day."""
        day, total = int(self.spec["day"]), int(self.spec["total_days"])
        beat = (f - self.nominal) / (edit.beats.period * edit.fps)
        if steps := self.seg.get("door_sequence"):
            # Mod doors turn the mod-card green and stay lit, so the grid reads as "these doors hold mods".
            glow = {}
            fill = steps.get("colour") == "mod"
            for i, n in enumerate(steps["doors"], start=steps["first_beat"]):
                u = beat - i
                if u >= 0:
                    if fill:
                        glow[n] = (EXTEND_MOD, smooth(clamp(u / 0.2)), "fill", math.sin(math.pi * clamp(u / 0.4)))
                    else:
                        lift = smooth(clamp(u / 0.24)) * (0.24 + 0.52 * (1 - smooth(clamp(u - 0.24))))
                        glow[n] = (YELLOW, lift)
            launch = smooth(clamp((beat - self.seg["beats"] + 1) / 0.25))
            if steps.get("finale") == "hyper" and beat >= steps["first_beat"]:
                # Launch day flashes through a Hyper Sonic style cycle, one colour per 4 frames.
                colour = HYPER_CYCLE[((f - self.nominal) // 4) % len(HYPER_CYCLE)]
                glow[total] = (colour, smooth(clamp((beat - steps["first_beat"]) / 0.2)), "fill",
                               0.35 * launch * math.sin(math.pi * clamp((beat - self.seg["beats"] + 1) / 0.5)))
            elif launch:
                glow[total] = (YELLOW, 0.95 * launch)
            canvas = self._teaser_grid(edit, f, day, total, glow,
                                       56 * (1 - ease_out(clamp(beat / 2))) - 16 * beat / self.seg["beats"])
            if fill and (legend := steps.get("legend")):
                show = smooth(clamp((beat - steps["first_beat"]) / 0.3))
                if show:
                    portrait = self.geo.fmt == "9x16"
                    plate = extend_label_plate(legend, EXTEND_MOD, 50 if portrait else 46)
                    x, y = (edit.W / 2, 1650) if portrait else (1600, 594)
                    centre_plate(canvas, plate, x, y - 14 * (1 - show), show)
            return canvas

        first_row = day // 5
        glow = {}
        for n in range(day + 1, total + 1):
            row = (n - 1) // 5
            peak = 2 + 2 * (row - first_row)
            opacity = 0.46 * smooth(clamp(1 - abs(beat - peak)))
            if opacity:
                glow[n] = (PAPER, opacity)
        hl = self.seg.get("highlight")
        if hl:
            # a gentle shared lift for the listed doors: up over a beat, held, down over a beat
            b0, b1 = hl["beats"]
            lift = hl.get("opacity", 0.3) * smooth(clamp(min(beat - b0 + 1, b1 + 1 - beat)))
            if lift > 0:
                for n in hl["doors"]:
                    if day < n <= total and lift > glow.get(n, (None, 0))[1]:
                        glow[n] = (YELLOW, lift)
        launch = 0.9 * smooth(clamp(1 - abs(beat - (self.seg["beats"] - 3)) / 1.5))
        if launch and total > day:
            glow[total] = (YELLOW, launch)

        return self._teaser_grid(edit, f, day, total, glow)

    def _teaser_grid(self, edit, f, day, total, glow, y_offset=0):
        cell, cy = (142, 594) if self.geo.fmt == "16x9" else (153, 985)
        grid = advent_grid(day, total, cell, math.inf, door_glow=glow)
        canvas = backdrop(edit, f)
        paste(canvas, grid, (edit.W - grid.shape[1]) / 2, cy - grid.shape[0] / 2 + y_offset)
        return canvas

    def _extend_interleave(self, f, edit):
        phase = self.seg["phase"]
        labeled = self.seg.get("diagram_labels", False)
        portrait = self.geo.fmt == "9x16"
        cx, cy = edit.W / 2, 1000 if portrait else 558
        engine_w, engine_h = (986, 226) if portrait else (1460, 196)
        scale = 1.23 if portrait else 1.77
        spacing = 323 if portrait else 453
        t = f - self.nominal
        events = [extend_frame(edit.beats, 0, b) for b in extend_actions(self.seg)]
        canvas = backdrop(edit, f)
        reveal = smooth(clamp(t / 24))
        if self.mutator_inserts and not portrait:
            cx, cy = 1390, 222
            engine_w, engine_h = 938, 104
            scale, spacing = 0.83, 265
        elif phase == "mutators":
            if labeled:
                cy = (784 if portrait else 414) - (32 if portrait else 16) * reveal
                engine_w, engine_h = (886, 150) if portrait else (1250, 126)
                scale = 1.13 if portrait else 1.35
                spacing = 287 if portrait else 382
            else:
                cy -= (162 if portrait else 64) * reveal
        colours = INTERLEAVE_COLOURS
        active = INTERLEAVE_MODULES.get(phase, ())
        contacts = [t - event for event in events]
        eject = self.seg.get("eject")
        since_eject = t - extend_frame(edit.beats, 0, eject["beat"]) if eject else -1
        cover = self.seg.get("cover_zoom")
        cover_opacity = smooth(clamp((t - cover["open_frame"]) / 8)) if cover else 0
        if phase == "roms" or active:
            direction = 1 if phase == "roms" else -1
            cy += direction * sum(dock_shake(age) for age in contacts)
        if since_eject >= 0:
            cy += dock_shake(since_eject)

        engine = extend_engine(engine_w, engine_h)
        top = round(cy - engine.shape[0] / 2)
        left = round(cx - engine.shape[1] / 2)
        yellow_y, red_y = DOCK_RULE_INSET, engine_h - DOCK_RULE_INSET - DOCK_RULE_HEIGHT
        yellow_x, rule_width = dock_rule(engine_w, engine_h, yellow_y)
        red_x, _ = dock_rule(engine_w, engine_h, red_y)
        face_bottom = top + engine_h
        mod_edge = top + engine.shape[0]
        bottom = cy + engine_h / 2  # Control-panel layout anchor.
        sockets = [cx - spacing, cx, cx + spacing]
        centre_plate(canvas, engine, cx, cy)

        if phase == "roms":
            for x, colour, since in zip(sockets, colours, contacts):
                lockon_pulse(canvas, x, top + yellow_y, left + yellow_x, rule_width, colour, since)
        for i, (label, colour) in enumerate(zip(("SONIC 1", "SONIC 2", "SONIC 3 &|KNUCKLES"), colours)):
            since = contacts[i] if phase == "roms" else LOCKON_RECOIL_FRAMES
            x = sockets[i]
            draw_lockon(canvas, label, colour, x, top, scale, since, cartridge=True, badge=False)
            if phase == "roms":
                snap_burst(canvas, x, top + round(15 * scale) - 4, since, colour, scale)
        if labeled:
            rom_opacity = smooth(clamp((contacts[1] - LOCKON_SETTLE_FRAMES) / 8)) if phase == "roms" else 1
            compact_dock = self.mutator_inserts and not portrait
            plate = extend_label_plate("YOUR ROMS", PAPER, 40 if compact_dock else 46)
            centre_plate(canvas, plate, cx, top - 120 * scale - (30 if compact_dock else 38), rom_opacity)

        mod_scale = scale * (1.18 if len(active) == 1 else 1)
        # A lone card is wide enough that keyway streaks would cross its top border; start them at its edges.
        burst_inner = (254 * mod_scale / 2 + 10) if len(active) == 1 and labeled else None
        for (_, colour_index, slot), since in zip(active, contacts):
            colour = EXTEND_MOD if labeled else colours[colour_index]
            pulse_age = since_eject if since_eject >= 0 else since
            lockon_pulse(canvas, sockets[slot], top + red_y, left + red_x, rule_width, colour, pulse_age)
        for (label, colour_index, slot), since in zip(active, contacts):
            if self.seg.get("flyin") and since < 0:
                continue
            colour = EXTEND_MOD if labeled else colours[colour_index]
            x = sockets[slot]
            if since_eject >= 0:
                duration = extend_frame(edit.beats, 0, 1)
                draw_mod_eject(canvas, label, slot, x, mod_edge, mod_scale, since_eject, duration)
                snap_burst(canvas, x, mod_edge - 4, since_eject, colour, mod_scale, burst_inner)
            else:
                draw_lockon(canvas, label, colour, x, mod_edge, mod_scale, since,
                            cartridge=False, badge=labeled, label_fade=cover_opacity)
                snap_burst(canvas, x, mod_edge - 4, since, colour, mod_scale, burst_inner)

        # A small traveling light keeps attention on the cards while their labels can be read.
        beat_frames = extend_frame(edit.beats, 0, 1)
        if eject:
            age = t - events[-1]
            if age >= 8 and since_eject < 0:
                slot, age = divmod(age, beat_frames)
                if slot < len(sockets):
                    lockon_pulse(canvas, sockets[slot], top + red_y, left + red_x, rule_width,
                                 EXTEND_MOD, age // 4)
        elif cover and phase == "snap_practice":
            age = t - events[0] - LOCKON_SETTLE_FRAMES
            length = cover["open_frame"] - events[0] - LOCKON_SETTLE_FRAMES
            if 0 <= age < length:
                u = age / length
                # Glint along the seated card's lit top rim (draw_lockon seats it at edge - 2 plus recoil).
                rim_y = mod_edge - 2 + lockon_recoil(t - events[0]) + round(3 * mod_scale) / 2
                centre_plate(canvas, slab(26, 3, PAPER, lean=0),
                             cx + (u - 0.5) * 145 * mod_scale, rim_y,
                             math.sin(math.pi * u) * 0.85)

        for flight, clip in self.flights:
            if flight.launch <= f < flight.contact:
                flight_scale = scale * (1.18 if clip else 1)
                draw_mod_flight(canvas, flight, f, clip, sockets[flight.slot], mod_edge, flight_scale)

        if labeled and phase == "mods":
            plate = extend_label_plate("MODS", EXTEND_MOD, 48)
            if self.seg.get("diagram_layout") == "detached":
                opacity = smooth(clamp((contacts[-1] - LOCKON_SETTLE_FRAMES) / 8))
                centre_plate(canvas, plate, cx, mod_edge + 144 * mod_scale + 42, opacity)
            else:
                centre_plate(canvas, plate, cx, face_bottom - 35)

        if phase == "snap_hello":
            x = sockets[2]
            start, travel = top - 32, bottom + 24 - (top - 32)
            for i, (label, colour) in enumerate(zip(("SPRITES", "SKY", "SFX"), (YELLOW, colours[0], PAPER))):
                if labeled:
                    pulse = t - events[0] - 3 - i * 14
                    if 0 <= pulse < 17:
                        opacity = min(clamp(pulse / 3), clamp((17 - pulse) / 4))
                        y = top + 38 + (engine_h - 76) * pulse / 17
                        plate = extend_label_plate(label, colour, 63 if portrait else 72)
                        centre_plate(canvas, plate, x, y, opacity)
                    continue
                pulse = t - events[0] - 7 - i * 15
                if not 0 <= pulse < 51:
                    continue
                u = smooth(clamp(pulse / 42))
                y = start + u * travel
                opacity = min(clamp(pulse / 4), clamp((51 - pulse) / 8))
                centre_plate(canvas, extend_dot(11, colour), x - 78, y, opacity)
                text = T(label, 39 if portrait else 44, colour, stroke=2, shadow=3)
                paste(canvas, text, x - 56, y - text.shape[0] / 2, opacity)
        if self.mutator_inserts:
            self._extend_mutator_inserts(canvas, f, bottom, events, portrait, reveal)
        elif phase == "mutators":
            if labeled:
                self._extend_labeled_controls(canvas, cx, bottom, t, events, portrait, reveal)
            else:
                self._extend_interleave_controls(canvas, cx, bottom, t, events, portrait, reveal)
        if cover_opacity:
            slot = active[0][2]
            self._expand_cover(canvas, f, edit, sockets[slot], mod_edge - 2, mod_scale,
                               cover["open_frame"], cover_opacity)
        return canvas

    def _expand_cover(self, canvas, f, edit, card_x, card_top, scale, open_frame, opacity):
        """Open the seated cover, then expand the live picture into its final layout."""
        t = f - self.nominal
        clip, c = self.cl[0]
        portrait = self.geo.fmt == "9x16"
        if portrait:
            win = c["win_v"][0]
            x, y, w, h = self._portrait_window(win, c["win_y"])
            target = (x, y - 10, w, h + 20)
            framed = self._framed_9_16(f, edit)
        else:
            _, (x, y, w, h) = self._framed_16_9_geometry(clip, c)
            target = (x - 8, y - 8, w + 16, h + 8)
            framed = self._framed_16_9(f, edit)

        # The initial screen fits the inner face where the Act Practice lettering sits.
        x, y, w, h = target
        pip_h = round(79 * scale)
        pip_w = round(pip_h * w / h)
        initial = (card_x - pip_w / 2, card_top + 94 * scale - pip_h / 2, pip_w, pip_h)
        zoom_start = open_frame + 4
        progress = smooth(clamp((t - zoom_start) / (self.f1 - self.nominal - zoom_start)))
        left, top, width, height = (round(start + progress * (end - start))
                                   for start, end in zip(initial, target))
        clear = smooth(clamp((progress - 0.18) / 0.74))
        if clear:
            if clear == 1:
                canvas[...] = backdrop(edit, f)
            else:
                canvas *= 1 - clear
                canvas += backdrop(edit, f) * clear

        cover = Image.fromarray(framed[y:y + h, x:x + w].astype(np.uint8))
        cover = arr(cover.resize((width, height), Image.Resampling.LANCZOS))
        region = canvas[top:top + height, left:left + width]
        if opacity == 1:
            region[...] = cover
        else:
            region[...] = region * (1 - opacity) + cover * opacity

    def _extend_mutator_inserts(self, canvas, f, bottom, events, portrait, reveal):
        """Keep both takes equally framed and put the speed takes under their slider icons."""
        t = f - self.nominal
        cx = canvas.shape[1] // 2
        width, height = (480, 336) if portrait else (640, 448)
        spacing = width // 2 + 16
        centres = (cx - spacing, cx + spacing)
        plate = mutator_insert_panel(portrait)
        y0 = round(bottom + 23) if portrait else 290
        panel_left = (canvas.shape[1] - plate.shape[1]) // 2
        paste(canvas, plate, panel_left, y0, reveal)
        rows = (118, 221) if portrait else (108, 192)
        left, right = centres[0] + 42, centres[1] - 42
        track_width = right - left
        folder = resolve(self.spec, self.seg["speed_icons"])
        pose = ("bd", "be")[(max(0, t) // 12) % 2]
        icons = (speed_icon(folder / f"sonic-wait-{pose}.png", 1.5),
                 speed_icon(folder / "super-sonic-idle.png", 1.5))
        active_row = 0 if t < events[1] else 1
        for index, (label, dy, contact) in enumerate(zip(("GRAVITY", "GAME SPEED"), rows, events)):
            y = y0 + dy
            active = index == active_row
            letters = T(label, 35 if portrait else 48, EXTEND_MUTATOR if active else PAPER,
                        stroke=0, shadow=0)
            paste(canvas, letters, panel_left + 25, y - letters.shape[0] / 2, reveal)
            if index == 0:
                progress = smooth(clamp((t - contact + 10) / 10))
                fraction = 0.66 - 0.40 * progress
                settle = contact
            else:
                progress = smooth(clamp((t - contact + 1) / 7))
                fraction = 0.08 + 0.84 * progress
                settle = contact + 6
            paste(canvas, slab(track_width, 19, INK, lean=0), left, y - 9, reveal)
            paste(canvas, slab(round(track_width * fraction), 9, (139, 185, 255), lean=0),
                  left, y - 4, reveal)
            knob_x = left + track_width * fraction
            centre_plate(canvas, slab(30, 43, EXTEND_MUTATOR), knob_x, y, reveal)
            extend_flash(canvas, knob_x, y - 29, t - settle, EXTEND_MUTATOR)
        for x, icon in zip(centres, icons):
            paste(canvas, icon, x - icon.shape[1] / 2, y0 + rows[1] + 33 - icon.shape[0], reveal)

        for begin, end, takes in self.mutator_inserts:
            if not begin <= f < end:
                continue
            age = f - begin
            push = round(20 * (1 - ease_out(clamp(age / 7))))
            top = y0 + plate.shape[0] + 22
            for side, (x, (clip, take, inputs)) in enumerate(zip(centres, takes)):
                frame = take["start"] + age
                x = x - width // 2 + (2 * side - 1) * push
                accent = (139, 185, 255) if side == 0 else EXTEND_MUTATOR
                paste(canvas, slab(width + 10, height + 67, accent, lean=0), x - 5, top - 5)
                paste(canvas, slab(width, 57, (26, 40, 104), lean=0), x, top + height)
                picture = clip.frame(frame).resize((width, height), Image.Resampling.NEAREST)
                canvas[top:top + height, x:x + width] = np.asarray(picture)
                label = T(take["label"], 34 if portrait else 38, accent, DISPLAY, stroke=0, shadow=0)
                paste(canvas, label, x + 16, top + height + (57 - label.shape[0]) / 2)
                pad = pad_glyph(inputs[frame], 19 if portrait else 21)
                paste(canvas, pad, x + width - pad.shape[1] - 14, top + height + (57 - pad.shape[0]) / 2)

    def _extend_labeled_controls(self, canvas, cx, bottom, t, events, portrait, reveal):
        detached = self.seg.get("diagram_layout") == "detached"
        plate = interleave_mutator_panel(portrait, detached)
        y0 = bottom + 28 + (1 - reveal) * 35
        panel_x = cx - 365 if detached and not portrait else cx
        centre_plate(canvas, plate, panel_x, y0 + plate.shape[0] / 2, reveal)
        track_x, span = (cx + 169, 364) if portrait else (cx - 159, 438)
        if detached and not portrait:
            track_x, span = panel_x + 193, 370
        rows = (156, 292) if portrait or detached else (205, 370)
        icon_dir = self.seg.get("speed_icons")
        for i, (contact, dy) in enumerate(zip(events, rows)):
            y = y0 + dy
            left, right = track_x - span / 2, track_x + span / 2
            progress = smooth(clamp((t - contact + 19) / 19))
            fraction = 0.68 - 0.35 * progress if i == 0 else 0.40 + 0.34 * progress
            if i == 1 and icon_dir:
                folder = resolve(self.spec, icon_dir)
                # The ROM WAIT script shows each of the two tap poses twice at six ticks per entry.
                pose = ("bd", "be")[(max(0, t) // 12) % 2]
                slow = speed_icon(folder / f"sonic-wait-{pose}.png")
                fast = speed_icon(folder / "super-sonic-idle.png")
                gap, inset = 12, 12
                right = min(right, panel_x + plate.shape[1] / 2 - fast.shape[1] - gap - inset)
                # Align the soles so both sprites stay grounded during the control's reveal.
                paste(canvas, slow, left - gap - slow.shape[1], y + 40 - slow.shape[0], reveal)
                paste(canvas, fast, right + gap, y + 40 - fast.shape[0], reveal * (0.82 + 0.18 * progress))
            width = round(right - left)
            knob_x = left + fraction * width
            paste(canvas, slab(width, 23, INK, lean=0), left, y - 11.5, reveal)
            paste(canvas, slab(max(1, round(width * fraction)), 11, (139, 185, 255), lean=0),
                  left, y - 5, reveal)
            centre_plate(canvas, slab(43, 61, EXTEND_MUTATOR), knob_x, y, reveal)
            extend_flash(canvas, knob_x, y - 39, t - contact, EXTEND_MUTATOR)

        if detached:
            self._extend_jump_effect(canvas, cx, y0, t, events[0], portrait, reveal)
            return

        arc_x = cx - 235 if portrait else cx + 162
        arc_y = y0 + (614 if portrait else 349)
        centre_plate(canvas, slab(527, 2, (70, 92, 170), lean=0), arc_x + 235, arc_y, reveal)
        lowered = t >= events[0]
        interleave_arc(canvas, arc_x, arc_y, t, lowered, reveal, magnification=2.35)
        label = "LOWER GRAVITY" if lowered else "STANDARD GRAVITY"
        letters = T(label, 42, (125, 187, 255), DISPLAY, stroke=0, shadow=0)
        centre_plate(canvas, letters, arc_x + 235, arc_y + 56, reveal)

    def _extend_jump_effect(self, canvas, cx, y0, t, contact, portrait, reveal):
        if portrait:
            # The line leaves the gravity row through the side gutter, then turns
            # back over the center of the canvas below the menu.
            paste(canvas, gravity_effect_arrow(True), cx + 260, y0 + 148, reveal)
            effect_x, title_y, ground_y = cx, y0 + 426, y0 + 645
        else:
            paste(canvas, gravity_effect_arrow(False), cx + 30, y0 + 146, reveal)
            effect_x, title_y, ground_y = cx + 485, y0 + 55, y0 + 320
        title = T("IN GAME: FLOATIER JUMP", 52, PAPER, BODY, stroke=2, shadow=0)
        centre_plate(canvas, title, effect_x, title_y, reveal)
        centre_plate(canvas, slab(620, 3, (70, 92, 170), lean=0), effect_x, ground_y, reveal)
        lowered = t >= contact
        interleave_arc(canvas, effect_x - 289, ground_y, t, lowered, reveal, magnification=2.9)
        standard = T("STANDARD GRAVITY", 38, JUMP_STANDARD if lowered else JUMP_ACTIVE, BODY,
                     stroke=2, shadow=0)
        centre_plate(canvas, standard, effect_x - 187 if lowered else effect_x, ground_y + 54, reveal)
        if lowered:
            lower = T("LOWER GRAVITY", 38, JUMP_ACTIVE, BODY, stroke=2, shadow=0)
            centre_plate(canvas, lower, effect_x + 187, ground_y + 54, reveal)

    def _extend_interleave_controls(self, canvas, cx, bottom, t, events, portrait, reveal):
        width, height = (910, 398) if portrait else (1090, 300)
        y0 = bottom + 53 + (1 - reveal) * 65
        centre_plate(canvas, extend_controls(width, height, ("GRAVITY", "GAME SPEED")), cx,
                     y0 + height / 2, reveal)
        for i, contact in enumerate(events):
            y = y0 + height * (0.25 + i * 0.5)
            # Leave a column beside the top track for the jump comparison.
            x = cx + (12 if portrait else -17)
            span = 234 if portrait else 290
            progress = smooth(clamp((t - contact + 19) / 19))
            fraction = 0.68 - 0.35 * progress if i == 0 else 0.40 + 0.34 * progress
            knob_x = x + (fraction - 0.5) * span
            centre_plate(canvas, slab(span, 17, INK), x, y, reveal)
            paste(canvas, slab(max(1, round(span * fraction)), 9, (139, 185, 255)),
                  x - span / 2, y - 4, reveal)
            centre_plate(canvas, slab(33, 45, YELLOW), knob_x, y, reveal)
            extend_flash(canvas, knob_x, y - 33, t - contact)
        interleave_arc(canvas, cx + (209 if portrait else 247), y0 + height * 0.41,
                       t, t >= events[0], reveal)

    def _extend_explainer(self, f, edit):
        phase = self.seg["phase"]
        portrait = self.geo.fmt == "9x16"
        cx, cy = edit.W / 2, 1050 if portrait else 609
        spacing = 254 if portrait else 297
        engine_w, engine_h = (788, 166) if portrait else (924, 166)
        t = f - self.nominal
        canvas = backdrop(edit, f)
        events = [extend_frame(edit.beats, 0, b) for b in EXTEND_ACTIONS[phase]]

        if phase == "mutators":
            rise = smooth(t / 28)
            cy -= (353 if portrait else 142) * rise
            centre_plate(canvas, extend_engine(engine_w, engine_h), cx, cy)
            self._extend_mutators(canvas, cx, t, events, portrait, rise)
            return canvas

        # The cartridge row stays docked as the expansion connectors open below.
        for i, (label, colour) in enumerate(zip(("SONIC 1", "SONIC 2", "SONIC 3 &|KNUCKLES"),
                                                  ((139, 175, 254), YELLOW, (245, 130, 122)))):
            x = cx + (i - 1) * spacing
            since = t - events[i]
            travel = 1 - smooth((since + 31) / 31) if phase == "roms" else 0
            y = cy - 135 - travel * (204 if portrait else 157)
            centre_plate(canvas, extend_tile(label, colour, True), x, y)

        if phase == "mods":
            for i, (label, colour) in enumerate(zip(("MODES", "OBJECTS", "LEVELS"), (YELLOW, (139, 175, 254), (245, 130, 122)))):
                x = cx + (i - 1) * spacing
                since = t - events[i]
                open_y = cy + 151
                travel = 1 - smooth((since + 29) / 29)
                bounce = 0.06 * math.sin(math.pi * clamp(since / 13))
                y = open_y + travel * (138 if portrait else 102) - bounce * 139
                opacity = smooth((t - i * 5) / 16)
                centre_plate(canvas, extend_tile(label, colour, False), x, y, opacity)

        # The bezel covers the plug tips once a tile reaches the dock.
        centre_plate(canvas, extend_engine(engine_w, engine_h), cx, cy)
        for i in range(3):
            x = cx + (i - 1) * spacing
            edge_y = cy + (82 if phase == "mods" else -87)
            since = t - events[i]
            edge_colour = YELLOW if phase == "mods" else PAPER
            centre_plate(canvas, slab(104, 8, INK), x, edge_y)
            if since >= 0:
                centre_plate(canvas, slab(66, 4, edge_colour), x, edge_y)
            extend_flash(canvas, x, edge_y + (26 if phase == "mods" else -22), since, edge_colour)
        return canvas

    def _extend_mutators(self, canvas, cx, t, events, portrait, reveal):
        width, height = (746, 570) if portrait else (876, 358)
        plate = extend_controls(width, height)
        pitch = height // 3
        y0 = (873 if portrait else 584) + (1 - reveal) * 60
        centre_plate(canvas, plate, cx, y0 + height / 2, reveal)
        for i, since in enumerate(t - event for event in events):
            y = y0 + pitch * (i + 0.5)
            x = cx + (83 if portrait else 48) + LEAN * (height / 2 - pitch * (i + 0.5))
            if i < 2:
                # The slider eases into its detent on the beat.
                progress = smooth((since + 18) / 18)
                fraction = (0.68 - 0.36 * progress) if i == 0 else (0.33 + 0.46 * progress)
                track = 255 if portrait else 335
                knob = (fraction - 0.5) * track
                centre_plate(canvas, slab(track, 19, INK), x, y, reveal)
                filled = max(1, round(track * fraction))
                paste(canvas, slab(filled, 9, (132, 181, 255)), x - track / 2, y - 4, reveal)
                centre_plate(canvas, slab(35, 49, YELLOW), x + knob, y, reveal)
                extend_flash(canvas, x + knob, y - 36, since)
            else:
                flip = smooth((since + 8) / 8)
                colour = BLUE if since >= 0 else INK
                centre_plate(canvas, slab(153, 65, colour), x, y, reveal)
                centre_plate(canvas, slab(66, 50, YELLOW if since >= 0 else PAPER), x - 39 + 78 * flip, y, reveal)
                state = T("ON" if since >= 0 else "OFF", 30, PAPER, stroke=0, shadow=0)
                centre_plate(canvas, state, x - 39 if since >= 0 else x + 39, y, reveal)
                extend_flash(canvas, x + 39, y - 42, since)


    # Door 12 switch plates (opt-in, kind = "switch"): the whole picture, swept from take A to take B on contact
    def pad_clip(self, f):
        """The clip whose inputs the pad shows: take B once a switch has swept, else the first clip."""
        if self.seg.get("kind") == "guide":      # the glimpse on screen, re-based so src() reads its own frames
            steps = guide_steps(self.spec_beats, self.seg)
            t = f - self.nominal
            i = max([k for k, s0 in enumerate(steps) if t >= s0] or [0])
            ci = self.seg["guide"]["option"][i].get("clip", i)
            if ci >= 0:
                c = self.cl[ci][1]
                return {**c, "start": c["start"] - steps[i]}
        sw = self.seg.get("switch")
        if sw and len(self.cl) > 1 and f >= self.nominal + extend_frame(self.spec_beats, 0, sw["contact_beat"]):
            return self.cl[1][1]
        return self.cl[0][1]

    @staticmethod
    @lru_cache(maxsize=8)
    def _switch_grid(oh, ow):
        ys, xs = np.mgrid[0:oh, 0:ow].astype(np.float32)
        return xs, ys

    def _switch(self, f, edit):
        g = switch_geo(self.spec, self.geo.fmt)
        seg = self.seg
        x0, y0, x1, y1 = seg.get("crop", [0, 0, 400, 196])
        k = g["scale"]
        W = edit.W
        py = g["pic_y"]
        t = f - self.nominal
        sw = seg.get("switch")
        contact = extend_frame(edit.beats, 0, sw["contact_beat"]) if sw else None
        sweep, hold, span = switch_timing(sw) if sw else (SWITCH_SWEEP, 0, SWITCH_SWEEP)
        canvas = backdrop(edit, f)

        def picture(i, a=x0, b=x1, kk=k):
            clip, c = self.cl[i]
            ow_ = round((x1 - x0) * k) if g.get("close_fill") and close else round((b - a) * kk)
            return view(clip, c["start"] + t, (a + b) / 2, (y0 + y1) / 2, b - a, y1 - y0, ow_, round((y1 - y0) * kk))

        close = sw.get("close") if sw else None
        tc = None if sw is None else t - contact
        split = sw.get("split", 0.5) if sw else 0.5
        edge_u = None
        if sw is None or tc < 0:
            img = picture(0)
        elif close:
            # hold: the 4:3 columns bracketed on the wide picture; then the frame closes to them and shows take B. With
            # `close_fill` (9:16) the closing frame keeps its width, so the 4:3 picture grows to full width.
            kc = k * (x1 - x0) / (close[1] - close[0]) if g.get("close_fill") else k
            if tc < hold:
                img = picture(0)
                ca, cb = round((close[0] - x0) * k), round((close[1] - x0) * k)
                a_in = smooth(clamp((tc + 1) / 6))
                img[:, :ca] *= 1 - 0.5 * a_in
                img[:, cb:] *= 1 - 0.5 * a_in
                for xb in (ca, cb):
                    img[:, max(0, xb - 4):xb + 4] = img[:, max(0, xb - 4):xb + 4] * (1 - a_in) + np.array(YELLOW, np.float32) * a_in
            elif tc < hold + sweep:
                u = smooth(clamp((tc - hold + 1) / sweep))
                ca_, cb_ = x0 + (close[0] - x0) * u, x1 - (x1 - close[1]) * u
                kk = k * (x1 - x0) / (cb_ - ca_) if g.get("close_fill") else k
                img = picture(0, ca_, cb_, kk)
            else:
                img = picture(1, *close, kc)
        elif tc >= span:
            img = picture(1)
        else:
            a_img, b_img = picture(0), picture(1)
            oh, ow = a_img.shape[:2]
            xs, ys = self._switch_grid(oh, ow)
            if not hold:
                u = ease_out(clamp((tc + 1) / sweep))
            elif tc < sweep:
                u = split * ease_out(clamp((tc + 1) / sweep))
            elif tc < sweep + hold:
                u = split
            else:
                u = split + (1 - split) * smooth(clamp((tc - sweep - hold + 1) / sweep))
            # the divider runs from fully left of the picture (u = 0) to fully right (u = 1); at `split` its middle
            # row crosses that fraction of the width
            edge = -LEAN * oh / 2 + u * (ow + LEAN * oh) + LEAN * (oh / 2 - ys)
            img = np.where((xs < edge)[..., None], b_img, a_img)
            for lo, hi, col in ((-9, -5, INK), (-5, 5, YELLOW), (5, 9, RED)):
                band = (xs >= edge + lo) & (xs < edge + hi)
                img[band] = np.array(col, np.float32)
            edge_u = u
        oh, ow = img.shape[:2]
        # the loupe: from contact through the sweep and a beat after, magnifying one native point
        if sw and (lp := sw.get("loupe")) and tc is not None and 0 <= tc < span + 24:
            kk = ow / (x1 - x0)
            ly = (lp["y"] - y0) * kk
            # by default the loupe straddles the held divider where it crosses row y, so it shows both states
            lx = (lp["x"] - x0) * kk if "x" in lp else -LEAN * oh / 2 + split * (ow + LEAN * oh) + LEAN * (oh / 2 - ly)
            a_l = smooth(clamp((tc + 1) / 6)) * smooth(clamp((span + 24 - tc) / 8))
            if a_l > 0:
                before = img.copy()
                switch_loupe(img, lx, ly, g["loupe_r"], lp.get("zoom", 3))
                if a_l < 1:
                    img = before * (1 - a_l) + img * a_l
        lx0 = (W - ow) // 2
        canvas[py:py + oh, lx0:lx0 + ow] = img
        rule = 8 if self.geo.fmt == "16x9" else 10
        canvas[py - rule:py, max(0, lx0 - (rule if lx0 else 0)):lx0 + ow + (rule if lx0 else 0)] = np.array(YELLOW, np.float32)
        if lx0 > 0:
            canvas[py:py + oh, lx0 - rule:lx0] = np.array(RED, np.float32)
            canvas[py:py + oh, lx0 + ow:lx0 + ow + rule] = np.array(RED, np.float32)
        if py + oh < edit.H:
            canvas[py + oh:py + oh + rule, max(0, lx0 - (rule if lx0 else 0)):lx0 + ow + (rule if lx0 else 0)] = np.array(RED, np.float32)
        # the two states named on the picture while both are on screen: after (lit) on the left, where the divider has
        # passed; before (dim) on the right
        if sw and (labels := sw.get("labels")) and tc is not None and 0 <= tc < span + 12:
            colour = SWITCH_COLOURS[sw["scope"]]
            a_s = smooth(clamp((tc + 1) / 5)) * smooth(clamp((span + 12 - tc) / 8))
            size = g["state_size"]
            cb, ca = switch_chip(labels[1], colour, size, True), switch_chip(labels[0], colour, size, False)
            m = 18
            if close:
                if tc < hold:
                    ca0 = lx0 + round((close[0] - x0) * k)
                    cb0 = lx0 + round((close[1] - x0) * k)
                    paste(canvas, ca, lx0 + m, py + m, a_s * clamp((hold - tc) / 6))
                    paste(canvas, cb, (ca0 + cb0) / 2 - cb.shape[1] / 2, py + m, a_s)
                else:
                    paste(canvas, cb, lx0 + ow / 2 - cb.shape[1] / 2, py + m, a_s)
            else:
                show_a = edge_u is None or edge_u < 0.98
                if show_a and edge_u is not None:
                    paste(canvas, ca, lx0 + ow - ca.shape[1] - m, py + m, a_s)
                paste(canvas, cb, lx0 + m, py + m, a_s)
        return canvas

    _switch_16_9 = _switch
    _switch_9_16 = _switch

    # Door 12 setup guide beat (opt-in, kind = "guide"): the panel steps down its options, each with its glimpse
    def _guide(self, f, edit):
        fmt = self.geo.fmt
        g = GUIDE_GEO[fmt]
        gd = self.seg["guide"]
        opts = gd["option"]
        colour = tuple(gd.get("colour", SWITCH_COLOURS["SETUP GUIDE"]))
        canvas = backdrop(edit, f)
        t = f - self.nominal
        steps = guide_steps(self.spec_beats, self.seg)
        i = max([k for k, s0 in enumerate(steps) if t >= s0] or [0])
        reveal = smooth(clamp((t + 1) / 10))
        enter = 1 - ease_out(clamp((t + 1) / 12))
        # the panel: slides in from the left (16:9) or up from below (9:16), then the highlight steps down it
        px, py, pw = g["panel"]
        ox, oy = (-90 * enter, 0) if fmt == "16x9" else (0, 70 * enter)
        plate = guide_panel(fmt, gd["title"], tuple((o["name"], o["note"], o.get("tag")) for o in opts), gd["footer"],
                            colour)
        paste(canvas, plate, px + ox, py + oy, reveal)
        age = t - steps[i]
        censored = bool(opts[i].get("censor"))
        landing = censored and 0 <= age < 12 and t >= steps[0]   # the payoff: the mosaic re-rolls every frame
        for k, o in enumerate(opts):
            lit = k == i and t >= steps[0]
            row = guide_row(fmt, o["name"], o["note"], o.get("tag"), lit, colour)
            ry = py + oy + g["header"] + k * g["row_h"] + 3
            paste(canvas, row, px + ox + 4, ry, reveal)
            if o.get("censor"):
                # an unannounced option: its real name and note, mosaicked past reading (censor-bar blocks)
                seed = censor_seed(f, age if k == i else None)
                grow = 1.5 if (k == i and landing and age < 6) else 1.0
                (nx, ny, nw, nh), (dx_, dy_, dw, dh) = guide_row_boxes(fmt, o["name"], o["note"])
                rx = px + ox + 4
                rb = (rx, round(ry) + 3, rx + pw - 8, round(ry) + g["row_h"] - 9)   # inside the row and its rules
                censor_rect(canvas, rx + nx, ry + ny, nw, nh, round(g["name_size"] * 0.55 * grow), seed, bounds=rb)
                censor_rect(canvas, rx + dx_, ry + dy_, dw, dh, round(g["note_size"] * 0.6 * grow), seed + 1, bounds=rb)
            if lit:
                extend_flash(canvas, px + ox + pw - 70, ry + 4, t - steps[k], colour)
        # the glimpse: the highlighted option's footage in a fixed 16:9 box (a 4:3 picture sits inside it)
        o = opts[i]
        k_ = g["k"]
        bw, bh = round(400 * k_), round(196 * k_)
        bx, by = g["box"]
        if fmt == "9x16":
            bx = (canvas.shape[1] - bw) // 2
        lh = g["label_h"]
        paste(canvas, slab(bw + 10, bh + 10 + lh, colour, lean=0), bx - 5, by - 5 + 40 * enter, reveal)
        box = np.zeros((bh, bw, 3), np.float32)
        box[:] = INK
        ci = o.get("clip", i)
        if ci >= 0:
            clip, c = self.cl[ci]
            x0, y0, x1, y1 = c.get("crop", [0, 0, 400, 196])
            ow, oh = round((x1 - x0) * k_), round((y1 - y0) * k_)
            img = view(clip, c["start"] + max(0, age), (x0 + x1) / 2, (y0 + y1) / 2, x1 - x0, y1 - y0, ow, oh)
            ix, iy = (bw - ow) // 2, (bh - oh) // 2
            box[iy:iy + oh, ix:ix + ow] = img[:, :, :3]
            if o.get("censor"):
                # the glimpse, mosaicked in native-pixel blocks (`censor_px`, default 16: two tiles); on landing the
                # blocks swell and the picture tears in horizontal bands for a few frames
                bpx = o.get("censor_px", 16) * k_ * (1.5 if landing and age < 6 else 1.0)
                seed = censor_seed(f, age)
                pic = box[iy:iy + oh, ix:ix + ow]
                mosaic(pic, round(bpx), round((seed * 5 % 16) * k_), round((seed * 9 % 16) * k_))
                if landing and age < 8:
                    bands = 7
                    for q in range(bands):
                        y0_, y1_ = q * oh // bands, (q + 1) * oh // bands
                        sh = int(round(((q * 37 + age * 11) % 9 - 4) * 6 * k_ * (1 - age / 8)))
                        pic[y0_:y1_] = np.roll(pic[y0_:y1_], sh, axis=1)
        else:
            note = T(o["note"], g["label_size"], PAPER, BODY, stroke=0, shadow=0)
            over_rgb = np.zeros((bh, bw, 4), np.float32)
            over_rgb[..., :3] = INK
            over_rgb[..., 3] = 255
            over(over_rgb, note, (bw - note.shape[1]) / 2, (bh - note.shape[0]) / 2)
            box = over_rgb[..., :3]
        # a step lands with a short flash of the guide colour on the new picture
        if 0 <= age < 6 and t >= steps[0] and i > 0:
            box = box + (np.array(colour, np.float32) - box) * (0.35 * (1 - age / 6))
        y_ = int(round(by + 40 * enter))
        region = canvas[y_:y_ + bh, bx:bx + bw]
        region[...] = region * (1 - reveal) + box * reveal
        seed = censor_seed(f, age)
        cb = round(g["label_size"] * 0.55)
        if lh:
            paste(canvas, slab(bw, lh, GUIDE_NAVY, lean=0), bx, y_ + bh, reveal)
            lab = T(o["label"], g["label_size"], colour, DISPLAY, stroke=0, shadow=0, tracking=1)
            paste(canvas, lab, bx + 18, y_ + bh + (lh - lab.shape[0]) / 2, reveal)
            if o.get("censor"):
                censor_rect(canvas, bx + 18, y_ + bh + (lh - lab.shape[0]) / 2, lab.shape[1], lab.shape[0], cb, seed + 2)
        else:
            chip = switch_chip(o["label"], colour, g["label_size"], True)
            paste(canvas, chip, bx + 14, y_ + 14, reveal)
            if o.get("censor"):
                censor_rect(canvas, bx + 14, y_ + 14, chip.shape[1], chip.shape[0], cb, seed + 2, pad=0)
        if g["caveat_size"] and o.get("caveat"):
            # under the glimpse (16:9) or under the panel (9:16)
            a_c = smooth(clamp((age + 1) / 8)) * reveal   # up from the step's first frame (guard() times it from there)
            if fmt == "9x16":
                cx_, yy = px + 4, py + oy + plate.shape[0] + 22
            else:
                cx_, yy = bx + 2, y_ + bh + lh + 18
            for ln in wrap(o["caveat"], g["caveat_size"], g["caveat_w"], BODY):
                im = T(ln, g["caveat_size"], GUIDE_MUTED, BODY, stroke=0, shadow=0)
                paste(canvas, im, cx_, yy, a_c)
                if o.get("censor"):
                    censor_rect(canvas, cx_, yy, im.shape[1], im.shape[0], round(g["caveat_size"] * 0.6), seed + 3)
                yy += im.shape[0] + 4
        return canvas

    _guide_16_9 = _guide
    _guide_9_16 = _guide

    # single footage
    def _single_16_9(self, f, edit):
        clip, c = self.cl[0]
        if c.get("fit") == "height":
            # the whole picture at full height, framed (for a stage the game draws narrower than 320)
            ax0, ax1 = c.get("active_x", [0, 320])
            nw = ax1 - ax0
            ow = int(round(nw * 1080 / 224))
            canvas = backdrop(edit, f)
            x = (1920 - ow) // 2
            canvas[:, x:x + ow] = view(clip, self.src(c, f), (ax0 + ax1) / 2, 112, nw, 224, ow, 1080)
            canvas[:, x - 10:x] = np.array(YELLOW, np.float32)
            canvas[:, x + ow:x + ow + 10] = np.array(RED, np.float32)
            return canvas
        if c.get("fit") == "width":
            # the whole frame across the full width (a mod drawn wider than 16:9), between rules
            nw, nh = clip.native_size()
            oh = int(round(nh * 1920 / nw))
            canvas = backdrop(edit, f)
            y = c.get("fit_y", (1080 - oh) // 2)
            canvas[y:y + oh] = view(clip, self.src(c, f), nw / 2, nh / 2, nw, nh, 1920, oh)
            canvas[max(0, y - 10):y] = np.array(YELLOW, np.float32)
            canvas[y + oh:y + oh + 10] = np.array(RED, np.float32)
            return canvas
        cx, cy = c.get("cam", [160, 94])
        z = c.get("zoom", 6)   # output pixels per game pixel (6 = 1:1 with the 0.6 masters)
        return view(clip, self.src(c, f), cx, cy, 1920 / z, 1080 / z, 1920, 1080)

    def _single_9_16(self, f, edit):
        clip, c = self.cl[0]
        g = self.geo
        canvas = backdrop(edit, f)
        if c.get("win_v"):
            # windows of the same frame, each scaled to the full width, stacked (UI-dense mods)
            y = c.get("win_y", g.panel_y) - self._frame_rise(f)
            for k, win in enumerate(c["win_v"]):
                x0, y0, x1, y1 = win[:4]
                xo, _, ow, h = self._portrait_window(win, y)
                if c.get("track_v") and k == c.get("track_win", 0):
                    # Door 22 recut4: this window's centre x follows a precomputed, smoothed per-source-frame
                    # track (JSON {source: {frame: [cx, cy]}}); width, height and y stay fixed
                    tr = _track(c["track_v"], c["source"])
                    n = int(round(self.src(c, f)))
                    cx = tr.get(n, tr[min(tr, key=lambda q: abs(q - n))])[0]
                    x0, x1 = cx - (x1 - x0) / 2, cx + (x1 - x0) / 2
                canvas[y:y + h, xo:xo + ow] = view(clip, self.src(c, f), (x0 + x1) / 2, (y0 + y1) / 2, x1 - x0, y1 - y0, ow, h)
                canvas[y - 10:y, xo:xo + ow] = np.array(YELLOW, np.float32)
                canvas[y + h:y + h + 10, xo:xo + ow] = np.array(RED, np.float32)
                y += h + 10 + c.get("win_gap", 16) + 10
            return canvas
        cx, cy = c.get("cam_v", [190, 120])
        z = c.get("zoom_v", 6)
        v = view(clip, self.src(c, f), cx, cy, g.W / z, g.panel_h / z, g.W, g.panel_h)
        canvas[g.panel_y:g.panel_y + g.panel_h] = v
        canvas[g.panel_y - 10:g.panel_y] = np.array(YELLOW, np.float32)
        canvas[g.panel_y + g.panel_h:g.panel_y + g.panel_h + 10] = np.array(RED, np.float32)
        return canvas

    def _portrait_window(self, win, y):
        x0, y0, x1, y1 = win[:4]
        ow = int(win[4]) if len(win) > 4 else self.geo.W
        return (self.geo.W - ow) // 2, y, ow, round((y1 - y0) * ow / (x1 - x0))

    # the whole frame at an integer scale under a caption band (UI-dense mod screens: no editorial type on the UI)
    @staticmethod
    def _framed_16_9_geometry(clip, c):
        nw, nh = clip.native_size()
        cx, cy = nw / 2, nh / 2
        if c.get("frame_box"):   # [x0, y0, x1, y1]: one region of a composed frame is the native picture
            bx0, by0, bx1, by1 = c["frame_box"]
            nw, nh, cx, cy = bx1 - bx0, by1 - by0, (bx0 + bx1) / 2, (by0 + by1) / 2
        k = c.get("frame_scale", 4)
        ow, oh = int(round(nw * k)), int(round(nh * k))
        x, y = (1920 - ow) // 2, c.get("frame_y", 1080 - oh)
        return (cx, cy, nw, nh), (x, y, ow, oh)

    def _frame_rise(self, f):
        return round(self.seg.get("frame_rise", 0) * clamp((f - self.nominal) / (self.f1 - self.nominal)))

    def _framed_16_9(self, f, edit):
        clip, c = self.cl[0]
        if c.get("win"):
            # opt-in (day 11 fixes, 4 Dec): fixed windows of the same frame stacked under the caption band, e.g. a
            # close crop of the action over the game's own HUD rows; each [x0, y0, x1, y1, out_width] is centred
            canvas = backdrop(edit, f)
            y = c.get("frame_y", 184) - self._frame_rise(f)
            for win in c["win"]:
                x0, y0, x1, y1 = win[:4]
                ow = int(win[4]) if len(win) > 4 else 1600
                h = round((y1 - y0) * ow / (x1 - x0))
                xo = (1920 - ow) // 2
                canvas[y:y + h, xo:xo + ow] = view(clip, self.src(c, f), (x0 + x1) / 2, (y0 + y1) / 2, x1 - x0, y1 - y0, ow, h)
                canvas[y - 8:y, xo - 8:xo + ow + 8] = np.array(YELLOW, np.float32)
                canvas[y:y + h, xo - 8:xo] = np.array(RED, np.float32)
                canvas[y:y + h, xo + ow:xo + ow + 8] = np.array(RED, np.float32)
                y += h + c.get("win_gap_16_9", 20)
            return canvas
        (cx, cy, nw, nh), (x, y, ow, oh) = self._framed_16_9_geometry(clip, c)
        y -= self._frame_rise(f)
        canvas = backdrop(edit, f)
        canvas[y:y + oh, x:x + ow] = view(clip, self.src(c, f), cx, cy, nw, nh, ow, oh)
        canvas[y - 8:y, x:x + ow] = np.array(YELLOW, np.float32)
        canvas[y:y + oh, x - 8:x] = np.array(RED, np.float32)
        canvas[y:y + oh, x + ow:x + ow + 8] = np.array(RED, np.float32)
        return canvas

    def _framed_9_16(self, f, edit):
        return self._single_9_16(f, edit)

    # three games at once
    def _triple_16_9(self, f, edit):
        panes = []
        for k, (clip, c) in enumerate(self.cl):
            t0 = self.nominal + int(round(k * edit.beats.period * edit.fps * c.get("stagger_beats", 1)))
            cx, cy = c.get("cam", [160, 94])
            # a 16:9 pane is the full 320 px width, so cx slides the picture inside its slice instead
            dx = -int(round((cx - 160) * 6))
            panes.append((t0, (lambda lf, clip=clip, c=c, t0=t0, cy=cy, dx=dx: np.roll(
                view(clip, self.src(c, t0 + lf), 160, cy, 320, 180, 1920, 1080), dx, axis=1)), None))
        img = pk.slanted_split(edit, f, panes, slant=-LEAN, bg=backdrop(edit, f))
        for k, (clip, c) in enumerate(self.cl):
            t0 = panes[k][0]
            if f >= t0 + 6 and c.get("label"):
                lab = tag_img(c["label"], 48)
                cxp = (k + 0.5) * edit.W / len(self.cl) - LEAN * (60 + lab.shape[0] / 2 - edit.H / 2)
                paste(img, lab, cxp - lab.shape[1] / 2, 60 + (1 - ease_out((f - t0 - 6) / 10)) * -120,
                      clamp((f - t0 - 6) / 8))
        return img

    def _triple_9_16(self, f, edit):
        g = self.geo
        canvas = backdrop(edit, f)
        n = len(self.cl)
        gap = 22
        sh = (g.tri_h - (n - 1) * gap) // n
        for k, (clip, c) in enumerate(self.cl):
            t0 = self.nominal + int(round(k * edit.beats.period * edit.fps * c.get("stagger_beats", 1)))
            if f < t0:
                continue
            y = g.tri_y + k * (sh + gap)
            cy = c.get("cy_strip", c.get("cam", [160, 94])[1])
            strip = view(clip, self.src(c, f), 160, cy, 320, sh * 320 / g.W, g.W, sh)
            u = ease_out((f - t0) / 16)
            x = int(round(-(1 - u) * g.W))
            vis = g.W + x
            if vis <= 0:
                continue
            canvas[y:y + sh, :vis] = strip[:, g.W - vis:]
            col = np.array((YELLOW, RED, BLUE)[k % 3], np.float32)
            canvas[y - 8:y, :vis] = col
            canvas[y + sh:y + sh + 8, :vis] = col
            if c.get("label") and f >= t0 + 6:
                lab = tag_img(c["label"], 46)
                paste(canvas, lab, 24 + x, y + 16, clamp((f - t0 - 6) / 8))
        return canvas

    # native above / beside engine
    def _panel_pair(self, f):
        return [view(clip, self.src(c, f), 160, 112, 320, 224, 960, 672) for clip, c in self.cl]

    def _compare_16_9(self, f, edit):
        canvas = backdrop(edit, f)
        a, b = self._panel_pair(f)
        y = 204
        canvas[y:y + 672, 0:960] = a
        canvas[y:y + 672, 960:1920] = b
        canvas[y:y + 672, 956:964] = np.array(YELLOW, np.float32)
        canvas[y - 8:y] = np.array(YELLOW, np.float32)
        canvas[y + 672:y + 680] = np.array(RED, np.float32)
        return canvas

    def _compare_9_16(self, f, edit):
        g = self.geo
        canvas = backdrop(edit, f)
        a, b = self._panel_pair(f)
        for img, y, col in ((a, g.cmp_y[0], YELLOW), (b, g.cmp_y[1], RED)):
            canvas[y - 8:y + 680, 52:1028] = np.array(col, np.float32)
            canvas[y:y + 672, 60:1020] = img
        return canvas

    # ---- stack (day 3): two wide takes of the same input, one above the other (e.g. normal vs native widescreen)
    def _stack(self, f, edit, rects, crop, zoom_key=None):
        """Two clips stacked, each framed in its colour (yellow, red). `crop` = (cx, width) of source pixels shown.
        guides = [x0, x1]: dashed yellow lines at those source columns (the original 320-pixel screen).
        rings_at = segment frame: each panel's HUD ring line lifts into a big box beside its panel and stays,
        with a red "≠" between them (the counts differ because the games did)."""
        canvas = backdrop(edit, f)
        seg = self.seg
        t = f - self.nominal
        cx, cw = crop
        cy, ch = 112, 224
        zt = seg.get(zoom_key) if zoom_key else None
        if zt:                                           # push in on [cx, cy, cw, ch] (source px), same aspect
            u = smooth(clamp((t - seg.get("zoom_from", 0)) / seg.get("zoom_frames", 30)))
            cx, cy, cw, ch = (a + (b - a) * u for a, b in zip((cx, cy, cw, ch), zt))
        fu = self.frozen(f)
        if fu is not None and seg["freeze"].get("zoom"):   # ease in on the focus after the flash, out before play
            fl = seg["freeze"]["frames"]
            t2 = fu * fl
            zz = 1 + (seg["freeze"]["zoom"] - 1) * smooth(clamp((t2 - 4) / 20)) * smooth(clamp((fl - t2) / 16))
            fx0, fy0 = seg["freeze"]["focus"]
            cx, cy, cw, ch = fx0 + (cx - fx0) / zz, fy0 + (cy - fy0) / zz, cw / zz, ch / zz
        cols = (YELLOW, RED)
        guides = seg.get("guides")
        hx0, hy0, hx1, hy1 = seg.get("hud", [252, 38, 332, 54])
        ra = seg.get("rings_at")
        z = smooth(clamp((t - ra) / 18)) if ra is not None else 0
        boxes = []
        for k, ((clip, c), (x, y, w, h)) in enumerate(zip(self.cl, rects)):
            n = self.src(c, f)
            canvas[y - 6:y + h + 6, x - 6:x + w + 6] = np.array(cols[k], np.float32)
            img = view(clip, n, cx, cy, cw, ch, w, h) * (1 - 0.35 * z)
            fu = self.frozen(f)
            if fu is not None:                           # photo-finish still: sepia, flash on the click
                fl = self.seg["freeze"]["frames"]
                g = img.mean(axis=2, keepdims=True)
                tint = np.concatenate([g * 1.07 + 18, g * 0.95 + 8, g * 0.78], axis=2)
                a = smooth(clamp(fu * fl / 6))
                img = img * (1 - 0.8 * a) + np.clip(tint, 0, 255) * 0.8 * a
                flash = max(0.0, 1 - fu * fl / 10)
                img = img * (1 - flash) + 255 * flash
            canvas[y:y + h, x:x + w] = img
            sc = w / cw
            if guides:
                for gx in guides:
                    xx = int(round(x + (gx - (cx - cw / 2)) * sc))
                    if x <= xx < x + w:
                        for yy in range(y, y + h, 22):
                            canvas[yy:min(yy + 12, y + h), xx - 2:xx + 2] = np.array(YELLOW, np.float32)
            fin = seg.get("finish")
            if fin and seg.get("track"):                 # a chequered finish line the tracked object crosses
                fx = int(round(x + (fin["x"] - (cx - cw / 2)) * sc))
                sq = max(6, int(round(3 * sc)))
                if x <= fx < x + w - 2 * sq and fin.get("style") == "pole":
                    band = max(8, int(round(8 * sc)))     # surveyor's pole: red/white bands, black edges
                    pw = 2 * sq
                    canvas[y:y + h, fx - 3:fx + pw + 3] = np.array((16, 16, 16), np.float32)
                    for yy in range(y, y + h, band):
                        on = ((yy - y) // band) % 2
                        canvas[yy:min(yy + band, y + h), fx:fx + pw] = \
                            np.array((235, 40, 40) if on else (250, 250, 250), np.float32)
                elif x <= fx < x + w - 2 * sq:
                    for yy in range(y, y + h, sq):
                        for j in range(2):
                            on = ((yy - y) // sq + j) % 2
                            canvas[yy:min(yy + sq, y + h), fx + j * sq:fx + (j + 1) * sq] = \
                                np.array((255, 255, 255) if on else (16, 16, 16), np.float32)
                fu = self.frozen(f)
                if fu is not None and k == fin.get("tape_pane", 1) and fin.get("tape"):
                    pos1 = _track(str(resolve(self.spec, seg["track"]["path"])), c["source"]).get(n)
                    nose = fin.get("nose", 0)
                    gap = (pos1[0] + nose - fin["x"]) if pos1 else 0     # + short of the pole, - past it
                    if abs(gap) >= 1:
                        fl = self.seg["freeze"]["frames"]
                        ext = smooth(clamp((fu * fl - 10) / 14))   # tape runs out from the pole
                        ty = int(round(y + (pos1[1] + fin.get("tape_dy", 20) - (cy - ch / 2)) * sc))
                        th = max(10, int(round(5 * sc)))
                        a0 = fx + 2 * sq if gap > 0 else fx                  # pole edge the tape leaves from
                        a1 = a0 + (fx + gap * sc - a0) * ext
                        lo, hi = int(min(a0, a1)), int(max(a0, a1))
                        if ext > 0 and hi > lo:
                            canvas[ty:ty + th, lo:hi] = np.array((255, 214, 0), np.float32)
                            canvas[ty + th:ty + th + 2, lo:hi] = np.array((16, 16, 16), np.float32)
                            for i in range(0, int(abs(gap)) + 1, 2):   # a tick per 2 px; long every 8
                                tx = int(round(fx + math.copysign(i, gap) * sc))
                                if lo <= tx < hi:
                                    tl = th if i % 8 == 0 else th // 2
                                    canvas[ty:ty + tl, tx:tx + 2] = np.array((16, 16, 16), np.float32)
                        if ext >= 1:
                            ta = clamp((fu * fl - 24) / 6)
                            lab = label_img(fin["tape"], None, int(fin.get("size", 40) * 0.8), ("yellow", "red")[k])
                            paste(canvas, lab, fx + 2 * sq + 8, ty + th + 14, ta)   # under the tape, right of the pole
                pos = _track(str(resolve(self.spec, seg["track"]["path"])), c["source"])
                nose = fin.get("nose", 0)                # leading edge offset from the tracked centre
                crossed = [k2 for k2 in sorted(pos) if k2 >= c["start"] and pos[k2][0] + nose <= fin["x"]]
                fz = seg.get("freeze")
                if crossed:                              # the crossing's output frame (after any freeze)
                    oc = self.nominal + crossed[0] - c["start"] + (fz["frames"] if fz and crossed[0] > fz["at"] else 0)
                if crossed and f >= oc and fin["labels"][k]:
                    pop = ease_out(clamp((f - oc) / 8))
                    lab = label_img(fin["labels"][k], None, int(fin.get("size", 40) * (0.6 + 0.4 * pop)),
                                    ("yellow", "red")[k])
                    paste(canvas, lab, fx + 2 * sq + 12, y + h - lab.shape[0] - 14, pop)
            tk = seg.get("track")
            if tk:                                       # tracking bracket on one object, in the panel's colour
                pos = _track(str(resolve(self.spec, tk["path"])), c["source"])
                p = pos.get(n)
                until = tk["until"][k]
                a = clamp((t - tk.get("from", 8)) / 8) * clamp((until + 10 - n) / 10)
                if p is not None and a > 0:
                    bw, bh = tk.get("box", [64, 34])
                    bracket(canvas, x + (p[0] - bw / 2 - (cx - cw / 2)) * sc, y + (p[1] - bh / 2 - (cy - ch / 2)) * sc,
                            bw * sc, bh * sc, cols[k], a, t=max(3, int(2.2 * sc)), L=int(9 * sc))
            if z > 0:
                sx0 = x + (hx0 - (cx - cw / 2)) * sc
                sy0 = y + hy0 * sc
                sw, sh = (hx1 - hx0) * sc, (hy1 - hy0) * sc
                bw, bh = seg.get("box", [400, 80])
                bx = x + w - bw - 40
                by = y + h / 2 - bh / 2
                cx0, cy0 = int(round(sx0 + (bx - sx0) * z)), int(round(sy0 + (by - sy0) * z))
                cww, chh = int(round(sw + (bw - sw) * z)), int(round(sh + (bh - sh) * z))
                hud = view(clip, n, (hx0 + hx1) / 2, (hy0 + hy1) / 2, hx1 - hx0, hy1 - hy0, cww, chh)
                canvas[cy0 - 6:cy0 + chh + 6, cx0 - 6:cx0 + cww + 6] = np.array(cols[k], np.float32)
                canvas[cy0:cy0 + chh, cx0:cx0 + cww] = hud
                boxes.append((cx0, cy0, cww, chh))
        if len(boxes) == 2 and z >= 1:
            u = clamp((t - ra - 18) / 8)
            ne = T("≠", int(110 * seg.get("ne_scale", 1.0)), RED, DISPLAY)
            (ax, ay, aw, ah), (bx2, by2, bw2, bh2) = boxes
            mx, my = ax + aw / 2, (ay + ah + by2) / 2
            paste(canvas, ne, mx - ne.shape[1] / 2, my - ne.shape[0] / 2, u)
        return canvas

    def _stack_16_9(self, f, edit):
        return self._stack(f, edit, [(200, 154, 1520, 426), (200, 620, 1520, 426)], (400, 800), "zoom_16_9")

    def _stack_9_16(self, f, edit):
        g = self.geo
        return self._stack(f, edit, [(60, g.cmp_y[0], 960, 538), (60, g.cmp_y[0] + 538 + 120, 960, 538)], (400, 400),
                           "zoom_9_16")

    # ---- grid (day 4): N synchronised panels in a cols x rows grid, each a crop box of its own frame
    GRID_REGION = {"16x9": (24, 210, 1872, 850), "9x16": (40, 540, 1000, 1180)}   # x, y, w, h below the caption

    def _grid(self, f, edit):
        """Panels in a grid (`grid_16_9`/`grid_9_16` = [cols, rows], default one row in 16:9, one column in 9:16).
        Each clip shows `box` = [x0, y0, x1, y1] game px (default the whole frame; `box_v` for 9:16), fitted into its
        cell and centred, between a yellow top rule and a red bottom rule. `follow_v = [w, dy]` (9:16): a w-px-wide
        window as tall as the cell's aspect allows, centred on the player (source `state` csv: x - cam_x,
        y - cam_y + dy, smoothed over +-20 frames) and kept inside the frame. Labels (`label`) sit above each panel
        (`label_pos_16_9`/`_9_16` = above | inside), panels rise in 10 frames, `stagger` (5) frames apart."""
        g = self.geo
        key = g.fmt.replace("x", "_")
        canvas = backdrop(edit, f)
        n = len(self.cl)
        cols, rows = self.seg.get(f"grid_{key}", [n, 1] if g.fmt == "16x9" else [1, n])
        rx, ry, rw, rh = self.seg.get(f"region_{key}", self.GRID_REGION[g.fmt])
        gap = self.seg.get(f"gap_{key}", 28 if g.fmt == "16x9" else 56)
        lpos = self.seg.get(f"label_pos_{key}", "above")
        lsize = self.seg.get(f"label_size_{key}", 40 if g.fmt == "16x9" else 40)
        cw, ch = (rw - (cols - 1) * gap) / cols, (rh - (rows - 1) * gap) / rows
        t = f - self.nominal
        for k, (clip, c) in enumerate(self.cl):
            u = smooth(clamp((t - k * self.seg.get("stagger", 5)) / 10))
            if u <= 0:
                continue
            col, row = k % cols, k // cols
            nw, nh = clip.native_size()
            n_src = self.src(c, f)
            fv = c.get("follow_v") if g.fmt == "9x16" else None
            if fv:
                bw = fv[0]
                bh = min(nh, bw * ch / cw)
                px, py = _follow(str(resolve(self.spec, self.spec["sources"][c["source"]]["state"])), n_src)
                cx = clamp(px, bw / 2, nw - bw / 2) if bw < nw else nw / 2
                cy = min(max(py + fv[1], bh / 2), nh - bh / 2)
                box = [cx - bw / 2, cy - bh / 2, cx + bw / 2, cy + bh / 2]
            else:
                box = c.get(f"box_v" if g.fmt == "9x16" else "box", c.get("box", [0, 0, nw, nh]))
            bx0, by0, bx1, by1 = box
            sc = min(cw / (bx1 - bx0), ch / (by1 - by0))
            ow, oh = int(round((bx1 - bx0) * sc)), int(round((by1 - by0) * sc))
            x = int(round(rx + col * (cw + gap) + (cw - ow) / 2))
            y = int(round(ry + row * (ch + gap) + (ch - oh) / 2 + (1 - u) * 60))
            img = view(clip, n_src, (bx0 + bx1) / 2, (by0 + by1) / 2, bx1 - bx0, by1 - by0, ow, oh)
            panel = np.concatenate([np.broadcast_to(np.array(YELLOW, np.float32), (8, ow, 3)), img,
                                    np.broadcast_to(np.array(RED, np.float32), (8, ow, 3))])
            ya, yb = max(0, y - 8), min(canvas.shape[0], y + oh + 8)   # a rising panel may start below the edge
            if yb > ya:
                region = canvas[ya:yb, x:x + ow]
                canvas[ya:yb, x:x + ow] = region * (1 - u) + panel[ya - (y - 8):yb - (y - 8)] * u
            if c.get("label") and t >= k * self.seg.get("stagger", 5) + 6:
                lab = label_img(c["label"], None, lsize, c.get("label_colour", "yellow"))
                a = clamp((t - k * self.seg.get("stagger", 5) - 6) / 8)
                if lpos == "above":
                    paste(canvas, lab, x - 4, y - 8 - lab.shape[0] + 4, a)
                else:
                    paste(canvas, lab, x + ow - lab.shape[1] - 12, y + 12, a)
        return canvas

    def _grid_16_9(self, f, edit):
        return self._grid(f, edit)

    def _grid_9_16(self, f, edit):
        return self._grid(f, edit)

    # ---- trace visualisations (day 2 r2): readout table and the whole-run graph
    def _rect_lerp(self, a, b, u):
        return [int(round(p + (q - p) * u)) for p, q in zip(a, b)]

    def _readout(self, f, edit, rects0, rects1, tbl):
        """Both panels shrink from the comparison layout into rects1; a table under them shows the trace
        fields on this frame, original against OpenGGF, and Sonic gets a tracking bracket in each panel."""
        canvas = backdrop(edit, f)
        t = f - (self.nominal - 0)
        u = smooth(clamp(t / 22))
        tr = trace_data(self.spec)
        n = self.src(self.cl[0][1], f)
        row = n - tr["base"]
        cols = (YELLOW, RED)
        for k, ((clip, c), r0, r1) in enumerate(zip(self.cl, rects0, rects1)):
            x, y, w, h = self._rect_lerp(r0, r1, u)
            canvas[y - 6:y + h + 6, x - 6:x + w + 6] = np.array(cols[k], np.float32)
            canvas[y:y + h, x:x + w] = view(clip, self.src(c, f), 160, 112, 320, 224, w, h)
            sx, sy = tr["sonic_screen"][k](row)
            a = clamp((t - 16) / 6)
            if a > 0:
                z = w / 320
                grow = 1 + 1.4 * (1 - ease_out(clamp((t - 16) / 10)))
                bw, bh = 34 * z * grow, 42 * z * grow
                bracket(canvas, x + sx * z - bw / 2, y + sy * z - bh / 2, bw, bh, (80, 255, 140), a,
                        t=max(3, int(2 * z)), L=int(9 * z))
        # table
        ta = clamp((t - 10) / 10)
        if ta <= 0:
            return canvas
        x0, y0, wt, rh, fs, lx, nx, rx = tbl
        pad = 18
        hdr = (label_img("ORIGINAL GAME", None, fs, "yellow"), label_img("OPENGGF", None, fs, "red"))
        paste(canvas, hdr[0], lx - hdr[0].shape[1] + 30, y0, ta)
        paste(canvas, hdr[1], rx - 20, y0, ta)
        ty = y0 + hdr[0].shape[0] + 10
        nf = len(TRACE_FIELDS)
        paste(canvas, slab(wt, rh * nf + 2 * pad, (14, 22, 70)), x0, ty, 0.94 * ta)
        for i, (name, *_rest) in enumerate(TRACE_FIELDS):
            ra = clamp((t - 12 - 2 * i) / 8)
            if ra <= 0:
                continue
            yy = ty + pad + i * rh
            nv, ev = tr["values"][0][i](row), tr["values"][1][i](row)
            same = nv == ev
            flash = clamp((t - 22 - 3 * i) / 2) * (0.18 + 0.5 * clamp(1 - (t - 24 - 3 * i) / 14))
            if same and flash > 0:
                paste(canvas, slab(rx - lx + 2 * fs, rh - 6, (40, 200, 110)), lx - fs, yy + 2, flash * ra)
            nm = T(name, int(fs * 0.86), (190, 202, 240), DISPLAY_I, stroke=0, shadow=0)
            paste(canvas, nm, nx - nm.shape[1] / 2, yy + (rh - nm.shape[0]) / 2 + 2, ra)
            lv, rv = mono_img(f"{nv:,}", int(fs * 0.95), YELLOW), mono_img(f"{ev:,}", int(fs * 0.95), (255, 128, 120))
            paste(canvas, lv, lx - lv.shape[1], yy + (rh - lv.shape[0]) / 2 + 2, ra)
            paste(canvas, rv, rx, yy + (rh - rv.shape[0]) / 2 + 2, ra)
            if t >= 22 + 3 * i:
                eq = T("=" if same else "≠", int(fs * 1.05), (90, 255, 150) if same else RED, DISPLAY, stroke=0, shadow=0)
                pop = 1 + 0.6 * (1 - ease_out(clamp((t - 22 - 3 * i) / 6)))
                for ex in (lx + 22, rx - 22):
                    paste(canvas, eq, ex - eq.shape[1] / 2, yy + (rh - eq.shape[0]) / 2, ra * clamp((t - 22 - 3 * i) / 3))
        return canvas

    def _readout_16_9(self, f, edit):
        return self._readout(f, edit, [(0, 204, 960, 672), (960, 204, 960, 672)],
                             [(150, 180, 640, 448), (1130, 180, 640, 448)],
                             (150, 632, 1640, 42, 36, 760, 960, 1160))

    def _readout_9_16(self, f, edit):
        g = self.geo
        return self._readout(f, edit, [(60, g.cmp_y[0], 960, 672), (60, g.cmp_y[1], 960, 672)],
                             [(36, 430, 480, 336), (564, 430, 480, 336)],
                             (36, 800, 1008, 46, 34, 400, 540, 680))

    def _graph(self, f, edit, gx0, gx1, gy0, gy1, ty, big, sy):
        """Sonic's X position over the whole checked run: the original as a thick yellow line, OpenGGF as a
        thin red line drawn on top of it; the counters run with the cursor."""
        canvas = backdrop(edit, f)
        t = f - self.nominal
        dur = self.f1 - self.nominal
        tr = trace_data(self.spec)
        nat, eng = tr["graph"]
        n = len(nat)
        p = smooth(clamp((t - 8) / (dur * 0.62)))
        k = max(2, int(p * (n - 1)) + 1)
        lo, hi = min(nat.min(), eng.min()), max(nat.max(), eng.max())
        im = Image.new("RGBA", (gx1 - gx0 + 40, gy1 - gy0 + 40), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        a = clamp((t + 4) / 10)
        for i in range(6):
            yy = 20 + (gy1 - gy0) * i / 5
            d.line((20, yy, gx1 - gx0 + 20, yy), fill=(40, 58, 140, 255), width=2)
        def pts(v):
            idx = np.unique(np.linspace(0, k - 1, min(k, 1400)).astype(int))
            return [(20 + (gx1 - gx0) * i / (n - 1), 20 + (gy1 - gy0) * (1 - (v[i] - lo) / (hi - lo))) for i in idx]
        if k > 1:
            d.line(pts(nat), fill=tuple(YELLOW) + (255,), width=max(8, (gy1 - gy0) // 40), joint="curve")
            d.line(pts(eng), fill=tuple(RED) + (255,), width=3, joint="curve")
            cx, cy = pts(eng)[-1]
            r = 11
            d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=(255, 255, 255, 255), width=4)
        paste(canvas, np.asarray(im, np.float32), gx0 - 20, gy0 - 20, a)
        title = T("SONIC'S X POSITION, EVERY FRAME", int(big * 0.36), WHITE, DISPLAY_I, stroke=0, shadow=0)
        paste(canvas, title, gx0, ty, a)
        leg = (label_img("ORIGINAL", None, int(big * 0.26), "yellow"), label_img("OPENGGF", None, int(big * 0.26), "red"))
        paste(canvas, leg[1], gx1 - leg[1].shape[1], ty, a)
        paste(canvas, leg[0], gx1 - leg[1].shape[1] - leg[0].shape[1] - 16, ty, a)
        done = int(round(p * tr["checked"]))
        c1 = T.__wrapped__(f"{done:,} FRAMES", big, WHITE, DISPLAY_I)   # changes every frame: keep it out of T's cache
        paste(canvas, c1, gx0, sy, a)
        diff = T.__wrapped__(f"{tr['diffs'][min(k, n) - 1]:,} DIFFERENCES", big, (90, 255, 150), DISPLAY_I)
        paste(canvas, diff, gx0 + c1.shape[1] + big * 0.5 if self.geo.fmt == "16x9" else gx0,
              sy if self.geo.fmt == "16x9" else sy + big * 1.1, a)
        flds = text("Checked on every frame: position, speed, ground speed, rings and camera", BODY,
                    int(big * 0.24), (196, 204, 226))
        paste(canvas, flds, gx0, sy + (big * 1.12 if self.geo.fmt == "16x9" else big * 2.25), a * clamp((t - 30) / 12))
        return canvas

    def _graph_16_9(self, f, edit):
        return self._graph(f, edit, 150, 1770, 270, 760, 186, 104, 820)

    def _graph_9_16(self, f, edit):
        return self._graph(f, edit, 60, 1020, 560, 1000, 470, 92, 1090)

    # ---- day 2 r4: the ring tick, the four bands, the picture check
    def _ringtick(self, f, edit, rects, boxes, eq_xy):
        """Play the pair until the frame before `tick`, freeze, lift each panel's HUD ring line into a big
        box, then step one frame: the counter changes in both on the same frame. With live = true the pair
        never freezes: the boxes lift at `lift` and follow the counters as they tick down."""
        canvas = backdrop(edit, f)
        seg = self.seg
        t = f - self.nominal
        c0 = self.cl[0][1]
        if seg.get("live"):
            # live = true: the footage keeps playing; the HUD boxes lift at `lift` and stay up, and each ring
            # change (from the trace, drawn 2 frames after its row) flashes both boxes and pops the "="
            tr = trace_data(self.spec)
            nv = tr["raw"][0]
            r = nv[:, 5]
            ticks = [tr["base"] + i + 2 - c0["start"] for i in range(1, len(r)) if r[i] != r[i - 1]]
            t_up = seg["lift"] - c0["start"] if "lift" in seg else seg.get("lift_after", 14)
            seen = [k for k in ticks if t_up < k <= t]
            t_step = seen[-1] if seen else 10 ** 9      # the latest change on screen
            first = seen[0] if seen else 10 ** 9
            n_t = c0["start"] + t
            z = smooth(clamp((t - t_up) / 18))
            dim = 0.45
        else:
            tick = seg["tick"]
            t_freeze = tick - 1 - c0["start"]          # segment frame showing the frame before the change
            t_step = t_freeze + seg.get("hold", 50)
            first = t_step
            n_t = c0["start"] + min(t, t_freeze) if t < t_step else tick + min(t - t_step, 0)
            z = smooth(clamp((t - t_freeze) / 18))
            dim = 0.62
        hx0, hy0, hx1, hy1 = seg.get("hud", [12, 38, 92, 54])
        cols = (YELLOW, RED)
        for k, ((clip, c), (x, y, w, h), (bx, by, bw, bh)) in enumerate(zip(self.cl, rects, boxes)):
            n = n_t - c0["start"] + c["start"]
            canvas[y - 6:y + h + 6, x - 6:x + w + 6] = np.array(cols[k], np.float32)
            pic = view(clip, n, 160, 112, 320, 224, w, h)
            canvas[y:y + h, x:x + w] = pic * (1 - dim * z)
            if z <= 0:
                continue
            s = w / 320
            sx0, sy0, sw, sh = x + hx0 * s, y + hy0 * s, (hx1 - hx0) * s, (hy1 - hy0) * s
            cx0, cy0 = sx0 + (bx - sx0) * z, sy0 + (by - sy0) * z
            cw, ch = int(round(sw + (bw - sw) * z)), int(round(sh + (bh - sh) * z))
            hud = view(clip, n, (hx0 + hx1) / 2, (hy0 + hy1) / 2, hx1 - hx0, hy1 - hy0, cw, ch)
            cx0, cy0 = int(round(cx0)), int(round(cy0))
            canvas[cy0 - 6:cy0 + ch + 6, cx0 - 6:cx0 + cw + 6] = np.array(cols[k], np.float32)
            canvas[cy0:cy0 + ch, cx0:cx0 + cw] = hud
        if t >= t_step:
            u = clamp((t - t_step) / 8)
            pop = 1 + 0.5 * (1 - ease_out(u))
            eq = T("=", int(150 * pop * eq_xy[2]), (90, 255, 150), DISPLAY)
            paste(canvas, eq, eq_xy[0] - eq.shape[1] / 2, eq_xy[1] - eq.shape[0] / 2, clamp((t - first) / 8))
            fl = 0 if seg.get("live") else clamp(1 - (t - t_step) / 10)   # live: no flash on each tick
            if fl > 0:
                for (bx, by, bw, bh) in boxes:
                    canvas[by:by + bh, bx:bx + bw] += 120 * fl
        return canvas

    def _ringtick_16_9(self, f, edit):
        return self._ringtick(f, edit, [(0, 204, 960, 672), (960, 204, 960, 672)],
                              [(100, 400, 720, 144), (1100, 400, 720, 144)], (960, 472, 1.0))

    def _ringtick_9_16(self, f, edit):
        g = self.geo
        return self._ringtick(f, edit, [(60, g.cmp_y[0], 960, 672), (60, g.cmp_y[1], 960, 672)],
                              [(120, g.cmp_y[0] + 268, 840, 168), (120, g.cmp_y[1] + 236, 840, 168)],
                              (540, (g.cmp_y[0] + 672 + g.cmp_y[1]) / 2, 1.4))   # big enough to cross both panels

    def _bands(self, f, edit, x0, x1, y0, gap, bh, lab_w, stat_y, big):
        """Four bands (position, speed, rings, camera) fill across the checked rows; each column of a band
        fills green only where every value in that group matched (red where one didn't). With clips, the
        pair keeps playing underneath, dimmed (footage = continuous runs)."""
        if self.cl:
            comp = self._compare_16_9(f, edit) if self.geo.fmt == "16x9" else self._compare_9_16(f, edit)
            canvas = comp * self.seg.get("dim", 0.22)
        else:
            canvas = backdrop(edit, f)
        t = f - self.nominal
        dur = self.f1 - self.nominal
        tr = trace_data(self.spec)
        nv, ev, checked = tr["raw"]
        p = smooth(clamp((t - 6) / (dur * 0.55)))
        a = clamp((t + 2) / 8)
        bx0 = x0 + lab_w
        bw = x1 - bx0
        rows = np.arange(1, checked + 1)
        upto = int(p * checked)
        for i, (name, idx) in enumerate(BAND_GROUPS):
            yy = y0 + i * (bh + gap)
            lab = T(name, int(bh * 0.55), WHITE, DISPLAY_I, stroke=0, shadow=0)
            paste(canvas, lab, x0, yy + (bh - lab.shape[0]) / 2, a)
            paste(canvas, slab(bw, bh, (24, 36, 96)), bx0, yy, a)
            if upto > 0:
                ok = np.all(nv[rows][:, idx] == ev[rows][:, idx], axis=1)[:upto]
                fw = int(bw * upto / checked)
                bad = np.nonzero(~ok)[0]
                fill = slab(fw, bh, (60, 210, 120))
                paste(canvas, fill, bx0, yy, a)
                for b in bad:
                    xx = bx0 + int(bw * b / checked)
                    canvas[yy:yy + bh, xx:xx + 3] = np.array(RED, np.float32)
                # tick marks every 1,000 frames
                for k in range(1000, upto, 1000):
                    xx = bx0 + int(bw * k / checked) + int(LEAN * bh / 2)
                    canvas[yy + 6:yy + bh - 6, xx:xx + 2] *= 0.6
        mark = self.seg.get("mark")
        if mark:
            mr = mark["frame"] - tr["base"]
            xx = bx0 + int(bw * mr / checked)
            ma = a * clamp((t - 6 - (dur * 0.55) * mr / checked) / 6)
            ytop, ybot = y0 - 30, y0 + 4 * (bh + gap) - gap + 10
            canvas[ytop:ybot, xx - 2:xx + 2] = canvas[ytop:ybot, xx - 2:xx + 2] * (1 - ma) + np.array(YELLOW, np.float32) * ma
            ml = text(mark["text"], SUB_I, int(bh * 0.4), YELLOW)
            paste(canvas, ml, xx - ml.shape[1] / 2, ytop - ml.shape[0] - 2, ma)
        done = int(round(p * checked))
        cnt = T.__wrapped__(f"{done:,} / {checked:,} FRAMES", int(big * 0.5), (196, 204, 226), DISPLAY_I, stroke=0, shadow=0)
        paste(canvas, cnt, x1 - cnt.shape[1], y0 + 4 * (bh + gap) - gap + 18, a)
        if p >= 1:
            u = clamp((t - 6 - dur * 0.55 - 6) / 10)
            st = T(self.seg.get("stat", "8 VALUES MATCHED ON ALL 10,058 FRAMES"), big, (90, 255, 150), DISPLAY_I)
            if st.shape[1] > x1 - x0:
                st = T(self.seg.get("stat_short", "8 VALUES MATCHED"), big, (90, 255, 150), DISPLAY_I)
            paste(canvas, st, x0 + (x1 - x0 - st.shape[1]) / 2 + (1 - ease_out(u)) * 60, stat_y, u)
        return canvas

    def _bands_16_9(self, f, edit):
        return self._bands(f, edit, 120, 1800, 230, 36, 88, 330, 770, 96)

    def _bands_9_16(self, f, edit):
        return self._bands(f, edit, 60, 1020, 560, 30, 84, 300, 1290, 70)

    def _pixelcheck(self, f, edit, vx, vy, vw, vh, note_y):
        """Freeze one frame, punch in on the boss, pin a ruler to the original's edge, then alternate the same
        crop from the original and the build before the fix (it hops), then the fixed build (it doesn't)."""
        canvas = backdrop(edit, f)
        seg = self.seg
        t = f - self.nominal
        pix = pixelcheck_data(self.spec, seg)
        T_Z0, T_Z1, T_A, T_FIX, T_END = 24, 54, 54, 170, self.f1 - self.nominal
        u = smooth(clamp((t - T_Z0) / (T_Z1 - T_Z0)))
        cx, cy, ww, wh = seg["window"]
        wcx, wcy = 160 + (cx - 160) * u, 112 + (cy - 112) * u
        cw, chh = 320 + (ww - 320) * u, 224 + (wh - 224) * u
        if t < T_A:
            which = "orig"
        elif t < T_FIX:
            which = ("orig", "old")[((t - T_A) // 25) % 2]
        else:
            which = ("fixed", "orig")[((t - T_FIX) // 25) % 2] if t >= T_FIX + 20 else "orig"
        img = pix[which]
        box = (wcx - cw / 2, wcy - chh / 2, wcx + cw / 2, wcy + chh / 2)
        pic = np.asarray(Image.fromarray(img).resize((vw, vh), Image.NEAREST, box=box), np.float32)
        canvas[vy - 8:vy + vh + 8, vx - 8:vx + vw + 8] = np.array({"orig": YELLOW, "old": RED, "fixed": (60, 210, 120)}[which], np.float32)
        canvas[vy:vy + vh, vx:vx + vw] = pic
        if u >= 1:
            s = vh / chh
            ry = int(round(vy + (pix["edge"] - box[1]) * s))
            canvas[ry - 2:ry + 2, vx:vx + vw] = np.array(YELLOW, np.float32)
            rl = label_img("THE ORIGINAL'S EDGE", None, 26, "yellow")
            paste(canvas, rl, vx + 14, ry - rl.shape[0] - 6, 1)
            names = {"orig": ("ORIGINAL GAME", "yellow"), "old": ("OPENGGF, BEFORE THE FIX", "red"),
                     "fixed": ("OPENGGF, FIXED", "navy")}
            lb = label_img(names[which][0], None, 40, names[which][1])
            paste(canvas, lb, vx + 18, vy + vh - lb.shape[0] - 18, 1)
            if T_A + 50 <= t < T_FIX + 20:
                call = label_img("1 PIXEL TOO HIGH", None, 46, "red")
                paste(canvas, call, vx + 14, ry + 10, clamp((t - T_A - 50) / 6))
            if t >= T_FIX:
                fx = T("FIXED", 110, (90, 255, 150), DISPLAY_I)
                pop = clamp((t - T_FIX) / 8)
                paste(canvas, fx, vx + vw - fx.shape[1] - 20, vy + vh - fx.shape[0] - 10, pop)
        note = text(seg.get("note", ""), BODY, 26, (196, 204, 226))
        paste(canvas, note, vx + (vw - note.shape[1]) / 2, note_y, clamp(t / 10))
        return canvas

    def _pixelcheck_16_9(self, f, edit):
        return self._pixelcheck(f, edit, 480, 210, 960, 672, 904)

    def _pixelcheck_9_16(self, f, edit):
        return self._pixelcheck(f, edit, 60, 560, 960, 672, 1262)


class Caption(Overlay):
    """Explainer caption: game tag (yellow plate with red tab) then one line in the display face.
    Both enter from the left with ease-out; the line follows 4 frames later; both leave in 8 frames.
    16:9 sits bottom-left over a shade (top-left for comparisons); 9:16 sits in the top band."""

    LAYOUT = {  # fmt, kind -> x, anchor, y, tag size, line size, max width, max lines
        ("16x9", "single"): (84, "bottom", 70, 46, 74, 1500, 2),
        ("16x9", "triple"): (84, "bottom", 70, 46, 74, 1500, 2),
        ("16x9", "compare"): (60, "top", 22, 42, 64, 1780, 1),
        ("16x9", "framed"): (60, "top", 22, 42, 64, 1780, 1),
        ("16x9", "readout"): (60, "top", 22, 42, 64, 1780, 1),
        ("16x9", "graph"): (60, "top", 22, 42, 64, 1780, 1),
        ("16x9", "pixelcheck"): (60, "top", 22, 42, 64, 1780, 1),
        ("16x9", "bands"): (60, "top", 22, 42, 64, 1780, 1),
        ("16x9", "ringtick"): (60, "top", 22, 42, 64, 1780, 1),
        ("16x9", "stack"): (60, "top", 22, 42, 64, 1780, 1),
        ("16x9", "grid"): (60, "top", 22, 42, 64, 1780, 1),
        ("9x16", "grid"): (52, "top", 216, 50, 76, 976, 2),
        ("16x9", "switch"): (60, "top", 22, 42, 60, 880, 1),     # Door 12 switch plates: left of the plate
        ("9x16", "switch"): (60, "top", 216, 50, 76, 960, 2),
        ("16x9", "guide"): (60, "top", 22, 42, 60, 1780, 1),     # Door 12 setup guide beat
        ("9x16", "guide"): (60, "top", 216, 50, 76, 960, 2),
        ("9x16", "single"): (52, "top", 216, 50, 76, 976, 2),
        ("9x16", "triple"): (52, "top", 216, 50, 76, 976, 2),
        ("9x16", "compare"): (52, "top", 108, 44, 58, 976, 2),
        ("9x16", "framed"): (52, "top", 216, 50, 76, 976, 2),
        ("9x16", "readout"): (52, "top", 108, 44, 58, 976, 2),
        ("9x16", "graph"): (52, "top", 108, 44, 58, 976, 2),
        ("9x16", "pixelcheck"): (52, "top", 108, 44, 58, 976, 2),
        ("9x16", "bands"): (52, "top", 108, 44, 58, 976, 2),
        ("9x16", "ringtick"): (52, "top", 108, 44, 58, 976, 2),
        ("9x16", "stack"): (52, "top", 108, 44, 58, 976, 2),
    }

    def __init__(self, f0, f1, tag, line, geo, kind="single", big=False, anchor=None):
        super().__init__(f0, f1)
        self.geo = geo
        if kind in ("advent_teaser", "extend_explainer"):
            kind = "framed"
        self.x0, self.anchor, self.y0, ts, ls, mw, ml = self.LAYOUT[(geo.fmt, kind)]
        self.top_shade = False
        if anchor == "top" and self.anchor == "bottom":   # footage with native UI along its bottom
            self.anchor, self.y0, self.top_shade = "top", 40, True
        if big:
            ts = int(ts * 1.1)
        self.big916 = geo.fmt == "9x16" and kind in ("single", "framed")
        if self.big916:
            self.x0, self.y0, ts = 60, 218, 54
            fit = next((q for q in range(124, 90, -2) if line and T(line, q).shape[1] <= 900), None)
            ls, mw, ml = (fit, 900, 1) if fit else (96, 900, 2)
        self.tag = tag_img(tag, ts) if tag else None
        self.lines = [T(ln, ls) for ln in (wrap(line, ls, mw, max_lines=ml) if line else [])]

    def draw(self, c, f, edit):
        u_out = clamp((self.f1 - f) / CAP_OUT)
        tag_h = self.tag.shape[0] + 8 if self.tag is not None else 0
        if self.anchor == "bottom":
            lh = sum(im.shape[0] - 14 for im in self.lines)
            y_line = edit.H - self.y0 - lh
            y_tag = y_line - tag_h
            paste(c, edit.bottom_shade(), 0, 0, clamp((f - self.f0) / 10) * smooth(u_out) * 0.9)
        else:
            y_tag = self.y0
            y_line = y_tag + tag_h
            if self.big916:                              # the line block sits centred between the tag row and the picture
                y_line = (402 if len(self.lines) < 2 else 390) - sum(im.shape[0] - 24 for im in self.lines) / 2 - 8
            if self.top_shade:
                paste(c, edit.top_shade(), 0, 0, clamp((f - self.f0) / 10) * smooth(u_out) * 0.9)
        x0 = self.x0
        if self.tag is not None:
            u = (f - self.f0) / CAP_IN
            dx = -(1 - ease_out(u)) * (self.tag.shape[1] + 140) - (1 - smooth(u_out)) * (self.tag.shape[1] + 140)
            paste(c, self.tag, x0 + dx, y_tag, clamp(u * 3) * smooth(u_out))
        y = y_line
        for k, im in enumerate(self.lines):
            u = (f - self.f0 - 4 - 2 * k) / CAP_IN
            dy = (1 - ease_out(u)) * 60
            dx = -(1 - smooth(u_out)) * 80
            paste(c, im, x0 + dx, y + dy, clamp(u * 2) * smooth(u_out))
            y += im.shape[0] - (24 if self.big916 else 14)


class Fixed(Overlay):
    """A static image that fades in/out (panel labels, footnotes, frame counters use Fn instead)."""

    def __init__(self, f0, f1, img, x, y, fade=8):
        super().__init__(f0, f1)
        self.img, self.x, self.y, self.fade = img, x, y, fade

    def draw(self, c, f, edit):
        a = clamp((f - self.f0) / self.fade) * clamp((self.f1 - f) / self.fade)
        paste(c, self.img, self.x, self.y, a)


class IntroCard(Overlay):
    """DAY N title card: a blue leaning band sweeps in from the left, a yellow strip from the right,
    a red tab drops from the top carrying the badge (Sonic 2 bands, Sonic 3 & Knuckles banner and
    title block, in original graphics); DAY N slides in from the right with overshoot, the feature
    name follows, the 25-door advent grid pops in with today's door last. The whole card then slides
    off to the right behind a band trail, revealing the first shot."""

    def __init__(self, f0, f1, spec, geo):
        super().__init__(f0, f1)
        self.spec, self.geo = spec, geo
        day, total = int(spec["day"]), int(spec.get("total_days", 25))
        self.day, self.total = day, total
        v = geo.fmt == "9x16"
        # opt-in `bonus = true` (6 Dec): an unnumbered bonus video. The card says BONUS (or `bonus_label`) where the
        # day number goes, and neither card shows the door grid or the day count
        self.bonus = spec.get("bonus", False)
        self.day_img = T(spec.get("bonus_label", "BONUS") if self.bonus else f"DAY {day}", spec.get("bonus_size", 250) if not v else spec.get("bonus_size_9_16", 230), WHITE)
        name = spec.get("card_title", spec["feature"]).upper()
        self.name_imgs = [T(ln, 96 if not v else 96, YELLOW) for ln in wrap(name, 96, 1000 if not v else 780,
                                                                             max_lines=3)]
        if spec.get("card_sub"):            # a smaller line under the feature name, e.g. "(STILL FAITHFUL)"
            self.name_imgs.append(T(spec["card_sub"].upper(), 60, WHITE))
        self.kicker = T(spec.get("kicker", "OPENGGF 0.8 ADVENT CALENDAR"), 44, INK, DISPLAY_I, stroke=0, shadow=0, tracking=6)
        self.kicker_v = T(spec.get("kicker", "OPENGGF 0.8 ADVENT CALENDAR"), 40, INK, DISPLAY_I, stroke=0, shadow=0, tracking=4)
        self.count = T(f"{day} / {total}", 64 if not v else 96, WHITE)

    def card(self, f, edit):
        g = self.geo
        t = f - self.f0
        v = g.fmt == "9x16"
        c = backdrop(edit, f)
        xs, ys, _ = edit.grids()
        # blue band from the left, with a yellow rule on its leaning edge
        reach = (0.72 if not v else 0.95) * g.W
        edge = -300 + (reach + 300) * ease_out((t + 3) / 12)
        b = xs - (edge + LEAN * (g.H / 2 - ys))
        m = b < 0
        c[m] = c[m] * 0.15 + np.array(BLUE, np.float32) * 0.85
        c[(b >= 0) & (b < 10)] = np.array(YELLOW, np.float32)
        # yellow strip from the right, carrying the kicker
        sy, sh = (776, 92) if not v else (760, 92)
        start = g.W + 200 - (g.W + 200 - 0.10 * g.W) * ease_out((t - 2) / 12)
        strip = (ys >= sy) & (ys < sy + sh) & ((xs - (start + LEAN * (sy + sh / 2 - ys))) >= 0)
        c[strip] = np.array(YELLOW, np.float32)
        kx = start + (60 if not v else 40) + LEAN * sh / 2
        kick = self.kicker if not v else self.kicker_v
        paste(c, kick, kx + (560 if not v else 70), sy + (sh - kick.shape[0]) / 2 + 2)
        # red tab dropping from the top with the badge (the S3K banner position)
        tab_x, tab_w = (150, 150) if not v else (64, 132)
        bd = badge(tab_w + 44)
        rest = sy + sh / 2 + bd.shape[0] / 2 - 14       # at rest the badge sits centred on the yellow strip
        bottom = -60 + (rest + 60) * ease_out((t - 1) / 13)
        if bottom > 0:
            tab_end = bottom + 14 - bd.shape[0] / 2         # the tab stops at the badge's centre, hidden behind it
            m = (xs >= tab_x) & (xs < tab_x + tab_w) & (ys < tab_end)
            c[m] = np.array(RED, np.float32)
            c[(xs >= tab_x + tab_w - 14) & (xs < tab_x + tab_w) & (ys < tab_end)] = np.array((150, 12, 20), np.float32)
            paste(c, bd, tab_x - 22, bottom - bd.shape[0] + 14)
        # title block from the right
        x_day, y_day = (390, 290) if not v else (236, 250)
        u = (t - 5) / 12
        if u > 0:
            dx = (1 - back(clamp(u), 1.4)) * 1100
            paste(c, self.day_img, x_day + dx, y_day, clamp(u * 3))
        y = y_day + self.day_img.shape[0] - 34
        for k, im in enumerate(self.name_imgs):
            u = (t - 9 - 2 * k) / 12
            if u > 0:
                dx = (1 - back(clamp(u), 1.4)) * 1100
                paste(c, im, x_day + 14 + dx, y, clamp(u * 3))
            y += im.shape[0] - 20
        if faces := self.spec.get("card_faces"):
            u = (t - 14) / 12
            if u > 0:
                im = card_face(faces, 13 if not v else 19, t)
                fx, fy = (1436, 262) if not v else (540 - im.shape[1] / 2, 930)
                paste(c, im, fx + (1 - back(clamp(u), 1.4)) * 1100, fy, clamp(u * 3))
        # advent grid: right of the title in 16:9 (the act-number position), below it in 9:16
        gx, gy, cell = (1452, 250, 70) if not v else (96, 900, 100)
        tg = t - 10
        if tg >= 0 and not self.bonus:
            grid = advent_grid(self.day, self.total, cell, tg)
            paste(c, grid, gx, gy)
            if tg > 20:
                cnt = self.count
                if not v:
                    paste(c, cnt, gx + grid.shape[1] / 2 - cnt.shape[1] / 2, gy + grid.shape[0] + 4, clamp((tg - 20) / 6))
                else:
                    paste(c, cnt, gx + grid.shape[1] + 20, gy + grid.shape[0] / 2 - cnt.shape[0] / 2, clamp((tg - 20) / 6))
        return c

    def draw(self, c, f, edit):
        g = self.geo
        t, n = f - self.f0, self.f1 - self.f0
        u = clamp((t - (n - REVEAL)) / REVEAL)
        card = self.card(f, edit)
        if u <= 0:
            c[...] = card
            return
        # slide the whole card off to the right; footage shows behind its leaning left edge
        shift = int(round(ease_in(u) * (g.W + 600)))
        moved = backdrop(edit, f).copy()
        if shift < g.W:
            moved[:, shift:] = card[:, :g.W - shift]
        edge = shift - 40
        m = sheet_mask(edit, edge, "right")
        c[m] = moved[m]
        band_trail(edit, c, edge, flip=False)


STACK_16_9 = (110, -30, 30)   # stacked 16:9 exit card: line1 top y, line2 y offset from line1 bottom, plate shift


EXIT_SETTLE = 22   # frames after exit_start until the last card element (the day count) has landed


def exit_card_text(spec):
    """The exit card's headline text, for the hold rule. The wordmark is read as a logo and the disclaimer is small
    print (it is also in every post), so neither counts."""
    ex = spec.get("exit", {})
    line1 = ex.get("line1", "IN OPENGGF")
    parts = [ex.get("line2", "0.7"), ex.get("date", "OUT NOW"), ex.get("url", "openggf.com")]
    if not spec.get("bonus"):
        parts.append(f"DAY {int(spec['day'])} / {int(spec.get('total_days', 25))}")
    if line1 not in ("IN OPENGGF", "OPENGGF"):
        parts.append(line1)
    if ex.get("note"):
        parts.append(ex["note"])
    return " ".join(parts)


def exit_hold_beats(spec, period):
    """Hold rule for the exit card (28 Nov): once its last element lands, the card stays fully up for 1.5 s plus
    all its text at 15 characters a second before the fade to black starts. Returns whole beats from exit_start."""
    import math
    need = 1.5 + len(exit_card_text(spec)) / 15
    return math.ceil((EXIT_SETTLE + need * 60 + ROM_FADE_FRAMES) / 60 / period - 1e-6)


class ExitCard(Overlay):
    """IN OPENGGF 0.7 / OUT NOW (mod days: MOD API IN 0.8 / 25 DECEMBER) / openggf.com, the day counter and the disclaimer, on a sheet that
    sweeps in from the left over the last shot (same band trail as the intro), then fades to black."""

    def __init__(self, f0, f1, spec, geo, bg_clip, bg_frame, bg_cam):
        super().__init__(f0, f1)
        self.spec, self.geo = spec, geo
        self.bg_clip, self.bg_frame, self.bg_cam = bg_clip, bg_frame, bg_cam
        v = geo.fmt == "9x16"
        ex = spec.get("exit", {})
        line1 = ex.get("line1", "IN OPENGGF")
        self.solo = line1 in ("IN OPENGGF", "OPENGGF")   # the wordmark already says OpenGGF: show only the version
        self.l1 = T(line1, 120 if not v else 120, WHITE)
        self.l2 = T(ex.get("line2", "0.7"), 230 if not v else 280, YELLOW)
        self.date = T(ex.get("date", "OUT NOW"), 84 if not v else 84, WHITE)
        self.url = T(ex.get("url", "openggf.com"), 76 if not v else 80, WHITE, DISPLAY_I)
        disc = ex.get("disclaimer", "Fan-made and free. Not affiliated with SEGA. Requires your own ROMs.")
        dl = [disc] if not v else wrap(disc, 42, 900, BODY, 4)
        self.disc = [text(d, BODY, 34 if not v else 42, (200, 208, 228)) for d in dl]
        self.note = label_img(ex["note"], None, 40 if not v else 34, "navy") if ex.get("note") else None
        self.count = T(f"DAY {int(spec['day'])} / {int(spec.get('total_days', 25))}", 56, WHITE)
        self.stack = not v and bool(ex.get("stack_16_9", False))   # line2 under line1 (a long line1)
        self._bg = None

    def bg(self, edit):
        if self._bg is None:
            g = self.geo
            im = self.bg_clip.frame(self.bg_frame)
            s = self.bg_clip.scale
            small = im.resize((max(1, int(im.width / s)), max(1, int(im.height / s))), Image.BOX)
            blur = small.filter(ImageFilter.GaussianBlur(2.2))
            cx, cy = self.bg_cam
            nat_w, nat_h = small.width, small.height
            vh = nat_h
            vw = vh * g.W / g.H
            if vw > nat_w:
                vw = nat_w
                vh = vw * g.H / g.W
            x0 = clamp(cx - vw / 2, 0, nat_w - vw)
            y0 = clamp(cy - vh / 2, 0, nat_h - vh)
            self._bg = arr(blur.resize((g.W, g.H), Image.BILINEAR, box=(x0, y0, x0 + vw, y0 + vh))) * 0.32
            self._bg += np.array(BG0, np.float32) * 0.45
        return self._bg

    def card(self, f, edit):
        g = self.geo
        t = f - self.f0 - (0 if self.spec.get("exit_cut") else REVEAL) + 8   # text starts arriving while the sweep finishes
        c = self.bg(edit).copy()
        st = backdrop(edit, f)
        c = c * 0.75 + st * 0.25
        xs, ys, _ = edit.grids()
        v = g.fmt == "9x16"
        if not v:
            # blue band behind the text block
            m = (xs - (1330 + LEAN * (g.H / 2 - ys))) < 0
            m &= (xs - (330 + LEAN * (g.H / 2 - ys))) >= 0
            c[m] = c[m] * 0.2 + np.array(BLUE, np.float32) * 0.8
            wm = wordmark(190)
            u = ease_out(clamp((t + 4) / 14))
            # one leaning line (parallel to the band) carries every left edge: lx(y) at an element's mid-height
            lx = lambda yc: 450 + LEAN * (540 - yc)
            red = slab(self.date.shape[1] + 70, self.date.shape[0] + 6, RED)
            urlc = T(self.spec.get("exit", {}).get("url", "openggf.com"), 80, INK, DISPLAY_I, stroke=0, shadow=0)
            yel = slab(urlc.shape[1] + 70, urlc.shape[0] + 6, YELLOW)
            TUCK, GAP = 30, 16                            # version under the wordmark; space between rows
            block = wm.shape[0] - TUCK + self.l2.shape[0] + GAP + red.shape[0] + GAP + yel.shape[0]
            y_wm = round(440 - block / 2)                 # centred in the band above the disclaimer
            wl = lx(y_wm + wm.shape[0] / 2) - ink_left(wm)
            paste(c, wm, wl, y_wm - (1 - u) * 80, clamp((t + 4) / 8))
            y_v = y_wm + wm.shape[0] - TUCK               # the version tucks under the wordmark
            if self.solo:                                 # right-aligned under "GF", on the lean
                right = wl + ink_right(wm) - LEAN * (y_v + self.l2.shape[0] / 2 - (y_wm + wm.shape[0] / 2))
                paste(c, self.l2, right - ink_right(self.l2) + (1 - back(clamp((t - 3) / 12), 1.6)) * 500, y_v,
                      clamp((t - 3) / 6))
                y_plates = y_v + self.l2.shape[0] + GAP
            else:                                         # MOD API IN 0.8: one row on the line
                x1 = lx(y_v + self.l2.shape[0] / 2) - ink_left(self.l1)
                y1 = y_v + self.l2.shape[0] - self.l1.shape[0] - 22
                paste(c, self.l1, x1 + (1 - ease_out(clamp(t / 10))) * 300, y1, clamp(t / 6))
                paste(c, self.l2, x1 + self.l1.shape[1] + 6 + (1 - back(clamp((t - 3) / 12), 1.6)) * 500, y_v,
                      clamp((t - 3) / 6))
                y_plates = y_v + self.l2.shape[0] + GAP
            u = clamp((t - 7) / 10)
            rx = lx(y_plates + red.shape[0] / 2) - LEAN * red.shape[0] / 2
            paste(c, red, rx + (1 - ease_out(u)) * -600, y_plates, clamp(u * 3))
            paste(c, self.date, rx + 46 + (1 - ease_out(u)) * -600, y_plates + 3, clamp(u * 3))
            u = clamp((t - 10) / 10)
            y_url = y_plates + red.shape[0] + GAP
            yx = lx(y_url + yel.shape[0] / 2) - LEAN * yel.shape[0] / 2
            paste(c, yel, yx + (1 - ease_out(u)) * -600, y_url, clamp(u * 3))
            paste(c, urlc, yx + 50 + (1 - ease_out(u)) * -600, y_url + 4, clamp(u * 3))
            if t >= 6 and not self.spec.get("bonus"):
                grid = advent_grid(int(self.spec["day"]), int(self.spec.get("total_days", 25)), 62, t - 6, today_pop=18)
                paste(c, grid, 1480, 250)
                paste(c, self.count, 1480 + grid.shape[1] / 2 - self.count.shape[1] / 2, 250 + grid.shape[0] + 4,
                      clamp((t - 24) / 6))
            if self.note is not None:
                paste(c, self.note, g.W / 2 - self.note.shape[1] / 2, 795, clamp((t - 10) / 10))
            for k, d in enumerate(self.disc):
                paste(c, d, g.W / 2 - d.shape[1] / 2, 900 + k * 44, clamp((t - 12) / 10))
        else:
            m = (ys > 230) & (ys < 1180)
            c[m] = c[m] * 0.2 + np.array(BLUE, np.float32) * 0.8
            c[(ys >= 222) & (ys < 230)] = np.array(YELLOW, np.float32)
            c[(ys >= 1180) & (ys < 1188)] = np.array(RED, np.float32)
            wm = wordmark(232)
            u = ease_out(clamp((t + 4) / 14))
            red = slab(self.date.shape[1] + 70, self.date.shape[0] + 6, RED)
            urlc = T(self.spec.get("exit", {}).get("url", "openggf.com"), 84, INK, DISPLAY_I, stroke=0, shadow=0)
            yel = slab(urlc.shape[1] + 70, urlc.shape[0] + 6, YELLOW)
            TUCK, GAP = 30, 18
            ver_h = self.l2.shape[0] if self.solo else self.l1.shape[0] - 20 + self.l2.shape[0]
            block = wm.shape[0] - TUCK + ver_h + GAP + red.shape[0] + GAP + yel.shape[0]
            y_wm = round(705 - block / 2)                 # centred in the band (230-1180)
            wl = g.W / 2 - wm.shape[1] / 2
            paste(c, wm, wl, y_wm - (1 - u) * 80, clamp((t + 4) / 8))
            y_v = y_wm + wm.shape[0] - TUCK
            y_red = y_v + ver_h + GAP
            y_yel = y_red + red.shape[0] + GAP
            if self.solo:                                 # right-aligned under "GF"
                paste(c, self.l2, wl + ink_right(wm) - ink_right(self.l2) + (1 - back(clamp((t - 3) / 12), 1.6)) * 500,
                      y_v, clamp((t - 3) / 6))
            else:
                paste(c, self.l1, g.W / 2 - self.l1.shape[1] / 2 + (1 - ease_out(clamp(t / 10))) * 300, y_v, clamp(t / 6))
                paste(c, self.l2, g.W / 2 - self.l2.shape[1] / 2 + (1 - back(clamp((t - 3) / 12), 1.6)) * 500,
                      y_v + self.l1.shape[0] - 20, clamp((t - 3) / 6))
            u = clamp((t - 7) / 10)
            x = g.W / 2 - red.shape[1] / 2
            paste(c, red, x + (1 - ease_out(u)) * -700, y_red, clamp(u * 3))
            paste(c, self.date, x + 46 + (1 - ease_out(u)) * -700, y_red + 3, clamp(u * 3))
            u = clamp((t - 10) / 10)
            x = g.W / 2 - yel.shape[1] / 2
            paste(c, yel, x + (1 - ease_out(u)) * -700, y_yel, clamp(u * 3))
            paste(c, urlc, x + 46 + (1 - ease_out(u)) * -700, y_yel + 4, clamp(u * 3))
            if t >= 6 and not self.spec.get("bonus"):
                grid = advent_grid(int(self.spec["day"]), int(self.spec.get("total_days", 25)), 46, t - 6, today_pop=18)
                gx = g.W / 2 - (grid.shape[1] + 24 + self.count.shape[1]) / 2
                paste(c, grid, gx, 1214)
                paste(c, self.count, gx + grid.shape[1] + 24, 1214 + grid.shape[0] / 2 - self.count.shape[0] / 2,
                      clamp((t - 24) / 6))
            for k, d in enumerate(self.disc):
                paste(c, d, g.W / 2 - d.shape[1] / 2, 1520 + k * 46, clamp((t - 12) / 10))
        return c

    def draw(self, c, f, edit):
        g = self.geo
        t = f - self.f0
        card = self.card(f, edit)
        if t < REVEAL and not self.spec.get("exit_cut"):
            u = ease_out(t / REVEAL)
            edge = -400 + (g.W + 800) * u
            m = sheet_mask(edit, edge, "left")
            c[m] = card[m]
            band_trail(edit, c, edge, flip=True)
        else:
            c[...] = card
        fade = ROM_FADE_FRAMES
        if f >= self.f1 - fade:
            c[...] = rom_fade(c, clamp(1 - (self.f1 - f) / fade), "to_black")


# ------------------------------------------------------------------------------------------ build

def build_day(e, spec_path, fmt):
    spec = load_spec(spec_path)
    geo = Geometry(fmt)
    e.geo = geo
    p = plan(spec, e.fps)
    clips = clips_for(spec["_path"], fmt)
    segs = p["segs"]
    # background shot under the intro card, then the segments, then the exit card's backdrop
    if not spec.get("no_intro"):
        first = segs[spec.get("card_after", 0)]
        e.S(Custom(p["card"][0], first["f0"] - first["pre"], lambda f, s, ed: backdrop(ed, f)))
    flights = tuple(extend_flights(p))
    for s in segs:
        inserts = mutator_insert_groups(s, p["beats"])
        e.S(Seg(s, clips, geo, spec, flights, inserts))
    e.S(Custom(p["exit_start"], p["total"], lambda f, s, ed: backdrop(ed, f)))
    e.total = p["total"]
    # captions
    for s in segs:
        seg = s["seg"]
        if (seg.get("tag") or seg.get("line")) and not os.environ.get("HS_NO_CAPTIONS"):  # thumbnails grab clean frames
            f0 = s["f0"] + (seg.get("wipe_frames", 16) if seg.get("transition") in MOVES else 0) + seg.get("caption_delay", 6)
            # caption_span = N (round3-h, opt-in): one caption held over this segment and the next N-1 (a montage)
            last_i = min(s["i"] + seg.get("caption_span", 1), len(segs)) - 1
            f1 = segs[last_i]["f1"] - seg.get("caption_early_out", 4)
            if last_i == len(segs) - 1 and not spec.get("exit_cut"):
                f1 = min(f1, p["exit_start"] - REVEAL - 2)
            key = fmt.replace("x", "_")
            e.O(Caption(f0, f1, seg.get(f"tag_{key}", seg.get("tag", "")), seg.get(f"line_{key}", seg.get("line", "")),
                        geo, seg.get("kind", "single"), big=seg.get("chapter", False),
                        anchor=seg.get(f"caption_anchor_{key}")))
        for ov in seg.get("overlay", []) if not os.environ.get("HS_NO_CAPTIONS") else []:
            add_overlay(e, spec, geo, s, ov, clips)
    for ov in spec.get("overlay", []) if not os.environ.get("HS_NO_CAPTIONS") else []:   # thumbnails: no labels either
        if ov.get("span") == "segments":   # from the first segment's arrival to the exit card's sweep
            lo, hi = segs[0]["f0"] + ov.get("from", 8), p["exit_start"] - REVEAL
            kinds, name = ov.get("kinds"), ov.get("name")
            if kinds is None and name is None:
                add_overlay(e, spec, geo, None, dict(ov, range=[lo, hi]), clips)
                continue
            # only over segments of the listed kinds that don't hide it by name (merging neighbours)
            runs = []
            for s in segs:
                ok = (kinds is None or s["seg"].get("kind", "single") in kinds) and name not in s["seg"].get("hide", [])
                if ok:
                    a, b = max(lo, s["f0"] - s["pre"]), min(hi, s["f1"])
                    if runs and runs[-1][1] >= a:
                        runs[-1][1] = b
                    else:
                        runs.append([a, b])
            for a, b in runs:
                add_overlay(e, spec, geo, None, dict(ov, range=[a, b]), clips)
            continue
        add_overlay(e, spec, geo, None, ov, clips)
    if any(s["seg"].get("switch") for s in segs) and not os.environ.get("HS_NO_CAPTIONS"):
        e.O(SwitchRail(segs[0]["f0"] + 6, p["exit_start"], spec, geo, p))   # Door 12: plates and the YOURS rail
    # cards
    if not spec.get("no_intro"):
        e.O(IntroCard(*p["card"], spec, geo))
    last = next(s for s in reversed(segs) if s["seg"].get("clip"))
    lc = last["seg"]["clip"][-1]
    bg = spec.get("exit_bg", {})   # optional: backdrop from another frame (e.g. before a fade to white)
    exit_reveal = 0 if spec.get("exit_cut") else REVEAL
    e.O(ExitCard(p["exit_start"] - exit_reveal, p["total"], spec, geo, clips[bg.get("source", lc["source"])],
                 bg.get("frame", lc["start"] + (last["f1"] - last["f0"]) - 1), bg.get("cam", lc.get("cam", [160, 112]))))
    # sound: one bed from frame 0 to the end, stingers on the cards and chapter wipes
    m = spec["music"]
    total_s = p["total"] / e.fps
    layer = sfx_layer(spec, p, e.fps)   # None unless a source declares `sfx` (days without it: unchanged)
    if layer is None:
        e.bed(str(resolve(spec, m["bed"])), 0, m.get("gain", 0.75), m.get("src_seconds", 0.0), length=total_s,
              fade_in=0.0, fade_out=m.get("fade_out", 0.6))
    else:
        bed_wav, fx_wav = layer
        e.bed(bed_wav, 0, m.get("gain", 0.75), 0.0, length=total_s, fade_in=0.0, fade_out=m.get("fade_out", 0.6))
        e.X(0, fx_wav, 1.0)
    st = spec.get("stingers", {})
    for cue in spec.get("cue", []):                   # a named sound at an output frame
        e.X(cue["frame"], str(resolve(spec, cue["path"])), cue.get("gain", 1.0))
    if st.get("intro"):
        e.X(p["card"][0] + st.get("intro_frame", 2), str(resolve(spec, st["intro"])), st.get("intro_gain", 1.0))
    if st.get("wipe"):
        for s in segs:
            if s["seg"].get("transition") == "wipe":
                e.X(s["f0"] - st.get("wipe_lead_frames", 2), str(resolve(spec, st["wipe"])), st.get("wipe_gain", 0.9))
    for s in segs:                                    # per-segment stinger on a source frame (e.g. a photo-finish click)
        segment = s["seg"]
        if segment.get("kind") == "extend_explainer" and (cue := segment.get("cue")):
            for beat in extend_actions(segment):
                frame = extend_frame(e.beats, s["f0"], beat)
                e.X(frame, str(resolve(spec, cue["path"])), cue["gain"] * st.get("cue_gain", 1.0))
        if eject := segment.get("eject"):
            frame = extend_frame(e.beats, s["f0"], eject["beat"])
            e.X(frame, str(resolve(spec, eject["path"])), eject["gain"])
        if (sw := segment.get("switch")) and (cue := sw.get("cue", spec.get("switch_cue"))):
            e.X(switch_contact(e.beats, s), str(resolve(spec, cue["path"])), cue["gain"])
        if segment.get("kind") == "guide" and (cue := segment["guide"].get("cue", spec.get("switch_cue"))):
            for step in guide_steps(e.beats, segment):
                e.X(s["f0"] + step, str(resolve(spec, cue["path"])), cue["gain"])
        if segment.get("kind") == "guide":   # an option's own sting (mystery pass: the censored row's payoff)
            for step, o in zip(guide_steps(e.beats, segment), segment["guide"]["option"]):
                if st_ := o.get("sting"):
                    e.X(s["f0"] + step + st_.get("offset", 0), str(resolve(spec, st_["path"])), st_["gain"])
        sg = s["seg"].get("stinger")
        if sg:
            c0 = s["seg"]["clip"][0]
            e.X(s["f0"] + sg["at"] - c0["start"], str(resolve(spec, sg["path"])), sg.get("gain", 1.0))
    if st.get("wipe"):
        for flight in flights:
            if flight.whoosh:
                e.X(flight.launch, str(resolve(spec, st["wipe"])), st.get("flyin_gain", st["wipe_gain"]))
    if st.get("exit"):
        e.X(p["exit_start"] - (0 if spec.get("exit_cut") else 2), str(resolve(spec, st["exit"])), st.get("exit_gain", 1.0))
    return p["total"]


REWIND_SPEED = {"half": 0.5, "normal": 1.0, "double": 2.0}


def bed_velocity(spec, p, n_frames):
    """The bed's read speed per output frame (2026-11-28, day 4): +1 = forward, -s = backwards at rewind speed s.
    A source's `rewinds = [[from, length, speed], ...]` (source frames; speed half|normal|double or a number) are the
    frames where that take is really rewinding; a segment's `bed_rewinds` overrides them. Each segment follows the
    clip whose sound plays (the sfx clip; the first clip without sfx). None when nothing declares rewinds."""
    vel = np.ones(n_frames, np.float32)
    found = False
    for s in p["segs"]:
        seg = s["seg"]
        clips = seg.get("clip", [])
        if not clips:
            continue
        withfx = [c for c in clips if "sfx" in spec["sources"][c["source"]]] or clips
        c = withfx[min(seg.get("sfx_clip", 0), len(withfx) - 1)]
        wins = seg.get("bed_rewinds", spec["sources"][c["source"]].get("rewinds", []))
        if not wins or not isinstance(c.get("start"), int):
            continue
        o0, o1 = s["f0"] - s["pre"], s["f1"]
        n = c["start"] + np.arange(o0, o1) - s["f0"]
        for w in wins:
            a, ln, sp = w[0], w[1], (w[2] if len(w) > 2 else "normal")
            sp = REWIND_SPEED.get(sp, sp) if isinstance(sp, str) else float(sp)
            inside = (n >= a) & (n < a + ln)
            vel[o0:o1][inside] = -sp
            found |= bool(inside.any())
    if found:
        r = np.flatnonzero(np.diff(np.concatenate([[0], (vel < 0).astype(np.int8), [0]])))
        print("  bed backwards (output s): " + ", ".join(
            f"{a / 60:.2f}-{b / 60:.2f} x{-vel[a]:g}" for a, b in zip(r[::2], r[1::2])))
    return vel if found else None


def warp_bed(bed, vel, spf, xfade):
    """Read the bed along a path whose speed is `vel` per output frame (linear interpolation; positions before the
    bed's start are silent). At every speed change the old path carries on and fades out under the new one over
    `xfade` samples (equal power), so a turn-around does not click."""
    vs = np.repeat(vel.astype(np.float64), spf)
    pos = np.concatenate([[0.0], np.cumsum(vs[:-1])])
    idx = np.arange(len(bed), dtype=np.float64)
    def read(ps):
        return np.stack([np.interp(ps, idx, bed[:, ch], left=0.0, right=0.0) for ch in (0, 1)], axis=1).astype(np.float32)
    out = read(pos)
    if xfade > 1:
        t = np.linspace(0, np.pi / 2, xfade)
        fin, fout = np.sin(t).astype(np.float32)[:, None], np.cos(t).astype(np.float32)[:, None]
        for k in np.flatnonzero(np.diff(vs)) + 1:
            m = min(xfade, len(out) - k)
            ghost = read(pos[k - 1] + vs[k - 1] * np.arange(1, m + 1))
            out[k:k + m] = out[k:k + m] * fin[:m] + ghost * fout[:m]
    return out


def sfx_ducks(segs, clips, beat_seconds, samples_per_frame, mix_gains):
    """Return raised-cosine ramps and the joins that share an unbroken SFX take."""
    ramps, joins = {}, set()
    for i, s in enumerate(segs):
        duck = s["seg"].get("sfx_duck")
        if duck is None:
            continue
        samples = round(duck["beats"] * beat_seconds * SR)
        db = duck["db"]
        if i == 0 or i == len(segs) - 1 or samples < 2 or not math.isfinite(db) or db >= 0:
            raise ValueError("sfx_duck needs two neighbours, a positive ramp and a negative dB gain")
        for j in (i, i + 1):
            left, right = segs[j - 1:j + 1]
            a, b = clips[j - 1:j + 1]
            if (j in joins or left["tail"] or right["pre"] or not a or not b
                    or a["source"] != b["source"]
                    or a["start"] + left["f1"] - left["f0"] != b["start"]
                    or left["seg"].get("sfx_gain", 1) != right["seg"].get("sfx_gain", 1)
                    or mix_gains.get(str(j - 1), 1) != mix_gains.get(str(j), 1)
                    or samples > (right["f1"] - right["f0"]) * samples_per_frame
                    or any(key in shot["seg"] for shot in (left, right)
                           for key in ("freeze", "sfx_drop", "game_music_from"))):
                raise ValueError("sfx_duck needs contiguous SFX clips at the same gain")
            joins.add(j)
        gain = 10 ** (db / 20)
        ramps[i] = (1, gain, samples)
        ramps[i + 1] = (gain, 1, samples)
    return ramps, joins


def sfx_layer(spec, p, fps):
    """The sound-effects layer (round3-f), for sources that declare `sfx`: a sound-effects-only take of the same
    capture (the music silenced), aligned so source frame n starts at sample (n + sfx_offset) * SR / fps. Each
    segment plays the slice under its picture, including any outgoing wipe tail. Effects crossfade over
    the picture wipe and fade on either side of a hard cut. The last segment fades out under the exit card's
    sweep. Bed ducking keeps its original segment timing and `sfx_fade_ms` envelope (default 10 ms).
    `music.exit_lift_db` (default 0) raises the bed across the exit card (from the first `exit_lift_from_kind` segment).
    Gain: `music.sfx_gain`, per source `sfx_gain`, per segment `sfx_gain`; per segment
    `sfx_drop = {at, db, ms}` fades the segment's effects to `db` over `ms` from source frame `at`. Optional
    ducking: `music.duck_db` (default 0 = off) lowers the bed by up to that much while the layer's smoothed RMS
    (10 ms attack, `duck_release_ms` default 300) reaches `duck_ref_db` (default -24 dBFS), in proportion below it.
    Gate-in (`sfx_gate_in`, default on): when a sound is already playing at a segment's first frame, the layer stays
    silent until the first 5 ms block under `sfx_gate_db` (-50 dBFS) within 0.6 s, so no effect starts mid-sound.
    `sfx_duck = {db, beats}` plays an otherwise silent segment with contiguous SFX, fading down on entry
    and up in the next segment.
    `sfx_mix_gains` trims the audible effects by zero-based segment index, preserving their sidechain level.
    Writes work/dayNN/audio/{bed-ducked,sfx-layer}.wav; returns their paths, or None when no source has `sfx`."""
    m = spec["music"]
    if not any("sfx" in src for src in spec["sources"].values()):
        return None
    spf = SR // fps
    total = p["total"]
    n_out = total * spf + SR
    fx = np.zeros((n_out, 2), np.float32)
    bedmask = np.zeros(n_out, np.float32)            # 1 where a segment plays its game's own music (bed out)
    fade = max(1, int(SR * m.get("sfx_fade_ms", 10) / 1000))
    cache = {}
    segs = p["segs"]
    duck = m.get("duck_db", 0.0)
    mix_gains = spec.get("sfx_mix_gains", {})
    sidechain = np.zeros_like(fx) if duck > 0 else None
    hard_cut = 5 * spf
    clips = []
    for s in segs:
        seg = s["seg"]
        withfx = []
        if ("sfx_duck" in seg or seg.get("kind", "single") in
                ("single", "framed", "compare", "readout", "ringtick", "stack", "grid", "switch")):
            withfx = [c for c in seg.get("clip", []) if "sfx" in spec["sources"][c["source"]]]
        if seg.get("kind") == "switch" and seg.get("switch") and len(withfx) > 1:
            withfx = withfx[1:]    # take B carries the segment (and its joins); take A is spliced in before contact
        clips.append(withfx[min(seg.get("sfx_clip", 0), len(withfx) - 1)] if withfx else None)
    ramps, joins = sfx_ducks(segs, clips, p["beats"].period, spf, mix_gains)
    # opt-in (day 11 voices, 5 Dec): `sfx_join = true` on a segment whose clip continues the previous segment's
    # take frame for frame keeps the effects unbroken across the cut (no fades, no gate-in), like an sfx_duck join,
    # so a line spoken across a reframing cut is not chopped
    for j in range(1, len(segs)):
        if segs[j]["seg"].get("sfx_join"):
            left, right, a, b = segs[j - 1], segs[j], clips[j - 1], clips[j]
            if (not a or not b or a["source"] != b["source"] or left["tail"] or right["pre"]
                    or a["start"] + left["f1"] - left["f0"] != b["start"]
                    or left["seg"].get("sfx_gain", 1) != right["seg"].get("sfx_gain", 1)
                    or mix_gains.get(str(j - 1), 1) != mix_gains.get(str(j), 1)):
                raise ValueError("sfx_join needs contiguous SFX clips of one take at the same gain")
            joins.add(j)
    for s, c in zip(segs, clips):
        if c is None:
            continue
        seg = s["seg"]
        i = s["i"]
        continuous_in, continuous_out = i in joins, i + 1 in joins
        src = spec["sources"][c["source"]]
        path = str(resolve(spec, src["sfx"]))
        if path not in cache:
            cache[path] = read_wav(path)
        a = cache[path]
        o0, o1 = s["f0"] - s["pre"], s["f1"]
        shot_samples = (o1 - o0) * spf
        tail = min(s["tail"], total - o1) * spf
        n0 = c["start"] + (o0 - s["f0"]) + src.get("sfx_offset", 0)
        piece = np.zeros((shot_samples + tail, 2), np.float32)
        lo, hi = max(0, n0 * spf), min(len(a), n0 * spf + len(piece))
        if hi > lo:
            piece[lo - n0 * spf:hi - n0 * spf] = a[lo:hi]
        if seg.get("kind") == "switch" and seg.get("switch"):
            # Door 12: take A's effects until the contact frame, then take B's, with a 10 ms equal-power crossfade
            ca = seg["clip"][0]
            pa_path = str(resolve(spec, spec["sources"][ca["source"]]["sfx"]))
            if pa_path not in cache:
                cache[pa_path] = read_wav(pa_path)
            wa = cache[pa_path]
            na = ca["start"] + (o0 - s["f0"]) + spec["sources"][ca["source"]].get("sfx_offset", 0)
            pa_piece = np.zeros_like(piece)
            alo, ahi = max(0, na * spf), min(len(wa), na * spf + len(pa_piece))
            if ahi > alo:
                pa_piece[alo - na * spf:ahi - na * spf] = wa[alo:ahi]
            k = (extend_frame(p["beats"], s["f0"], seg["switch"]["contact_beat"]) - o0) * spf
            xf = SR // 100
            w = np.clip((np.arange(len(piece)) - k) / xf, 0, 1).astype(np.float32)
            piece = pa_piece * np.cos(w * np.pi / 2)[:, None] + piece * np.sin(w * np.pi / 2)[:, None]
        if not continuous_in and m.get("sfx_gate_in", True):                 # skip a sound already playing at the cut (a clipped jump)
            blk = SR // 200                               # 5 ms blocks
            nb = min(shot_samples // blk, int(SR * 0.6) // blk)
            if nb:
                rms = np.sqrt((piece[:nb * blk] ** 2).mean(axis=1).reshape(nb, blk).mean(axis=1) + 1e-12)
                thr = 10 ** (m.get("sfx_gate_db", -50.0) / 20)
                if rms[0] > thr:
                    quiet = np.nonzero(rms < thr)[0]
                    if len(quiet):
                        piece[:quiet[0] * blk] = 0
                        print(f"  sfx gate-in: {c['source']} @ {n0}: {quiet[0] * blk * 1000 // SR} ms skipped")
        fz = seg.get("freeze")                          # photo finish: the effects hold silent with the picture
        if fz and not fz.get("ring_out"):
            cut = (s["pre"] + fz["at"] - c["start"]) * spf
            hold = fz["frames"] * spf
            if 0 <= cut < shot_samples:
                piece = np.concatenate([piece[:cut], np.zeros((hold, 2), np.float32), piece[cut:]])[:len(piece)]
                piece[max(0, cut - fade):cut] *= np.linspace(1, 0, cut - max(0, cut - fade), dtype=np.float32)[:, None]
        dr = seg.get("sfx_drop")                        # {at = source frame, db = -15, ms = 200}: a quick fade to low
        if dr:
            k = (dr["at"] - n0) * spf
            n = max(1, int(SR * dr.get("ms", 200) / 1000))
            lo_g = 10 ** (dr.get("db", -15.0) / 20)
            env = np.ones(len(piece), np.float32)
            i0, i1 = max(0, k), max(0, min(len(piece), k + n))
            if i1 > i0:
                env[i0:i1] = np.linspace(1, lo_g, k + n - k, dtype=np.float32)[i0 - k:i1 - k]
            env[max(0, k + n):] = lo_g
            piece *= env[:, None]
        gm = seg.get("game_music_from")
        if gm is not None and "music_take" in src:      # the take with its music on, from source frame gm
            mp = str(resolve(spec, src["music_take"]))
            if mp not in cache:
                cache[mp] = read_wav(mp)
            b = cache[mp]
            mus = np.zeros_like(piece)
            mlo, mhi = max(0, n0 * spf), min(len(b), n0 * spf + len(piece))
            if mhi > mlo:
                mus[mlo - n0 * spf:mhi - n0 * spf] = b[mlo:mhi]
            ramp = int(SR * 0.05)
            w = np.clip((np.arange(len(piece)) - (gm - n0) * spf) / ramp, 0, 1).astype(np.float32)
            piece = piece * (1 - w[:, None]) + mus * w[:, None] * src.get("music_take_gain", 1.0) / max(
                1e-6, m.get("sfx_gain", 1.0) * src.get("sfx_gain", 1.0) * seg.get("sfx_gain", 1.0))
            region = slice(o0 * spf, o1 * spf)
            bedmask[region] = np.maximum(bedmask[region], w[:shot_samples])
        if i in ramps:
            start_gain, end_gain, samples = ramps[i]
            t = np.linspace(0, np.pi, samples, dtype=np.float32)
            envelope = start_gain + (end_gain - start_gain) * (0.5 - 0.5 * np.cos(t))
            piece[:len(t)] *= envelope[:, None]
            piece[len(t):] *= end_gain
        last = s is segs[-1]
        g = m.get("sfx_gain", 1.0) * src.get("sfx_gain", 1.0) * seg.get("sfx_gain", 1.0)
        if sidechain is not None:
            # Preserve the old ducking input, including the original fades at the cuts.
            detector = piece[:shot_samples].copy()
            fin = min(fade, shot_samples)
            fout = min(REVEAL * spf if last else fade, shot_samples)
            if not continuous_in:
                detector[:fin] *= np.linspace(0, 1, fin, dtype=np.float32)[:, None]
            if not continuous_out:
                detector[-fout:] *= np.linspace(1, 0, fout, dtype=np.float32)[:, None]
            sidechain[o0 * spf:o1 * spf] += detector * g

        incoming_wipe = seg.get("wipe_frames", 16) * spf if seg.get("transition") in ("wipe", "sweep") else 0
        fin = min(incoming_wipe or (fade if s is segs[0] else hard_cut), len(piece))
        exit_fade = REVEAL * spf if last and not spec.get("exit_cut") else hard_cut
        fout = min(tail or exit_fade, len(piece))
        # Complementary raised cosines keep a wipe level when both shots share the same capture.
        if not continuous_in:
            t = np.linspace(0, np.pi, fin, dtype=np.float32)
            piece[:fin] *= (0.5 - 0.5 * np.cos(t))[:, None]
        if not continuous_out:
            t = np.linspace(0, np.pi, fout, dtype=np.float32)
            piece[-fout:] *= (0.5 + 0.5 * np.cos(t))[:, None]
        fx[o0 * spf:o1 * spf + tail] += piece * (g * mix_gains.get(str(s["i"]), 1.0))
    wd = work_dir(spec) / "audio"
    wd.mkdir(parents=True, exist_ok=True)
    bed = read_wav(str(resolve(spec, m["bed"])))[int(m.get("src_seconds", 0.0) * SR):]
    vel = bed_velocity(spec, p, total + fps)
    if vel is not None:                               # rewinds run the bed backwards (bed_rewinds)
        bed = warp_bed(bed, vel, spf, int(SR * m.get("bed_rewind_xfade_ms", 12) / 1000))
    bed = bed[:n_out]
    bed = np.concatenate([bed, np.zeros((n_out - len(bed), 2), np.float32)]) if len(bed) < n_out else bed
    if bedmask.any():                                 # bed out under game music: 100 ms down, 400 ms back up
        dn, up = math.exp(-1 / (SR * 0.1 / 4)), math.exp(-1 / (SR * 0.4 / 4))
        sm, lvl = np.empty_like(bedmask), 0.0
        for i in range(0, n_out, 48):                     # 1 ms steps
            v = bedmask[i]
            k = dn if v > lvl else up
            lvl = v + (lvl - v) * k ** 48
            sm[i:i + 48] = lvl
        bed = bed * (1 - sm * (1 - 10 ** (m.get("game_music_bed_db", -60.0) / 20)))[:, None]
    if duck > 0:
        blk = SR // 100                                   # 10 ms blocks
        nb = n_out // blk
        rms = np.sqrt((sidechain[:nb * blk] ** 2).mean(axis=1).reshape(nb, blk).mean(axis=1) + 1e-12)
        env = np.zeros(nb, np.float32)
        rel = math.exp(-10.0 / m.get("duck_release_ms", 300))
        lvl = 0.0
        for i, r in enumerate(rms):                       # 10 ms attack (one block), exponential release
            lvl = r if r > lvl else lvl * rel + r * (1 - rel)
            env[i] = lvl
        amt = np.clip(env / (10 ** (m.get("duck_ref_db", -24.0) / 20)), 0, 1)
        gain_blk = 1 - (1 - 10 ** (-duck / 20)) * amt
        gain = np.interp(np.arange(n_out), np.arange(nb) * blk + blk / 2, gain_blk).astype(np.float32)
        bed = bed * gain[:, None]
    for s in segs:
        seg = s["seg"]
        if accent := seg.get("bed_accent"):
            src_delta = accent["at"] - seg["clip"][0]["start"]
            freeze = seg.get("freeze")
            if freeze and not freeze.get("ring_out") and accent["at"] >= freeze["at"]:
                src_delta += freeze["frames"]
            centre = (s["f0"] + src_delta) * spf
            offsets = np.array([-3, 0, 5, 20]) * spf
            lo, hi = centre + offsets[[0, -1]]
            depth = 10 ** (-accent.get("db", 1.5) / 20)
            env = np.interp(np.arange(lo, hi), centre + offsets, [1, depth, depth, 1])
            bed[lo:hi] *= env[:, None]
    # opt-in (Door 12 review pass, 5 Dec): `music.exit_lift_db` raises the bed across the exit card, ramping up while
    # the last segment's effects fade under the card's sweep, so a bed-only exit holds level with bed-plus-effects
    if lift := m.get("exit_lift_db", 0.0):
        at = p["exit_start"]
        if kind := m.get("exit_lift_from_kind"):     # e.g. "guide": the lift starts with that bed-only segment
            at = next(s["f0"] for s in segs if s["seg"].get("kind") == kind)
        a0, a1 = max(0, (at - REVEAL) * spf), at * spf
        env = np.ones(len(bed), np.float32)
        g = 10 ** (lift / 20)
        env[a0:a1] = np.linspace(1, g, max(0, min(a1, len(bed)) - a0), dtype=np.float32)
        env[a1:] = g
        bed = bed * env[:, None]
    bed_wav, fx_wav = wd / "bed-ducked.wav", wd / "sfx-layer.wav"
    write_wav(bed_wav, bed)
    write_wav(fx_wav, fx)
    return str(bed_wav), str(fx_wav)


def add_overlay(e, spec, geo, s, ov, clips):
    """Spec-driven extras. kind = label (fixed image), counter (source frame number), note (small text)."""
    kind = ov["kind"]
    fmt = geo.fmt
    if "formats" in ov and fmt not in ov["formats"]:    # e.g. formats = ["16x9"]: one format only
        return
    pos = ov.get(f"pos_{fmt.replace('x', '_')}") or ov.get("pos")
    f0 = (s["f0"] if s else 0) + ov.get("from", 0)
    f1 = (s["f1"] if s else e.total) - ov.get("until_end", 0)
    if s is None and "range" in ov:
        f0, f1 = ov["range"]
    if kind == "label":
        key = fmt.replace('x', '_')
        img = label_img(ov.get(f"text_{key}", ov["text"]), ov.get(f"sub_{key}", ov.get("sub")) or None,
                        ov.get(f"size_{key}", ov.get("size", 44)), ov.get("colour", "yellow"))
        x, y = pos
        if x == "centre":
            x = geo.W / 2 - img.shape[1] / 2
        elif x < 0:
            x = geo.W + x - img.shape[1]
        e.O(Fixed(f0, f1, img, x, y))
    elif kind == "note":
        img = text(ov.get(f"text_{fmt.replace('x', '_')}", ov["text"]), BODY,
                   ov.get(f"size_{fmt.replace('x', '_')}", ov.get("size", 30)), (196, 204, 226))
        x, y = pos
        if x == "centre":
            x = geo.W / 2 - img.shape[1] / 2
        e.O(Fixed(f0, f1, img, x, y))
    elif kind == "text":
        # display type with a promo_kit entrance, centred on pos (e.g. a film's own title over its shot)
        key = fmt.replace('x', '_')
        col = {"yellow": YELLOW, "white": WHITE}[ov.get("colour", "white")]
        img = T(ov.get(f"text_{key}", ov["text"]), ov.get(f"size_{key}", ov.get("size", 120)), col,
                DISPLAY_I if ov.get("italic") else DISPLAY, ov.get("stroke"), ov.get("shadow"), ov.get("tracking", 0))
        x, y = pos
        if x == "centre":
            x = geo.W / 2
        shade = ov.get(f"shade_{key}")
        if shade:
            e.O(pk.Fn(f0, f1, lambda c, f, o, ed, sh=shade: paste(
                c, ed.top_shade() if sh == "top" else ed.bottom_shade(), 0, 0,
                clamp((f - o.f0) / 10) * clamp((o.f1 - f) / 10) * 0.9)))
        e.O(pk.Txt(f0, f1, img, x, y, enter=ov.get("enter", "fade"), leave=ov.get("leave", "fade"), centre=True,
                   dur=ov.get("dur", 10), out_dur=ov.get("out_dur", 8)))
    elif kind == "pad":
        # a controller between the panels lighting the held buttons (pulses = true adds press pulses to targets)
        key = fmt.replace('x', '_')
        size = ov.get(f"size_{key}", ov.get("size", 60))
        travel = ov.get("travel", 9)
        def draw(c, f, o, ed, pos=pos, size=size, key=key, ov=ov):
            sh = ed.shot_at(f)
            if not isinstance(sh, Seg):
                return
            if ov.get("input_state"):      # the shown source's own state.csv input column (day 4: many takes)
                c0 = sh.pad_clip(f)
                inputs, row = state_input_bits(str(resolve(spec, spec["sources"][c0["source"]]["state"]))), sh.src(c0, f)
            elif ov.get("input_log"):        # an input log (capture frame n = row n) instead of a trace
                inputs, row = input_log_bits(str(resolve(spec, ov["input_log"]))), sh.src(sh.cl[0][1], f)
            else:
                tr = trace_data(spec)
                inputs, row = tr["inputs"], sh.src(sh.cl[0][1], f) - tr["base"]
            fade = ov.get("fade_frames", 8)
            a = clamp((f - o.f0) / fade) * clamp((o.f1 - f) / fade) if fade else 1
            pad = pad_glyph(inputs(row), size)
            x, y = pos
            px = ed.W / 2 - pad.shape[1] / 2 if x == "centre" else x
            # optional (pulses = true): a dotted line to each target and a pulse along it on every new press
            targets = ov.get(f"targets_{key}", ov.get("targets")) if ov.get("pulses", False) else None
            ix, iy = int(round(px)), int(round(y))
            ph, pw = pad.shape[:2]
            y0, y1, x0, x1 = max(0, iy), min(c.shape[0], iy + ph), max(0, ix), min(c.shape[1], ix + pw)
            # the lines and pulses start under the pad: keep them out of its footprint, so a fading pad
            # shows the backdrop through it, not yellow squares
            under = c[y0:y1, x0:x1].copy()
            start = (px + pad.shape[1] / 2, y + pad.shape[0] / 2)
            for tx, ty in targets or ():
                n = 24
                for i in range(n):
                    q = i / n
                    xx, yy = start[0] + (tx - start[0]) * q, start[1] + (ty - start[1]) * q
                    c[int(yy) - 2:int(yy) + 2, int(xx) - 2:int(xx) + 2] = c[int(yy) - 2:int(yy) + 2, int(xx) - 2:int(xx) + 2] * (1 - 0.6 * a) + np.array((70, 96, 190), np.float32) * 0.6 * a
            # pulses: frames where a button went down within the last travel frames
            for age in range(travel + 6):
                r = row - age
                now, before = inputs(r), inputs(r - 1)
                if not (now & ~before):
                    continue
                q = clamp(age / travel)
                for tx, ty in targets or ():
                    xx, yy = start[0] + (tx - start[0]) * q, start[1] + (ty - start[1]) * q
                    rad = 11 if age < travel else 11 + (age - travel) * 7
                    al = a if age < travel else a * (1 - (age - travel) / 6)
                    c[max(0, int(yy) - rad):int(yy) + rad, max(0, int(xx) - rad):int(xx) + rad] = (
                        c[max(0, int(yy) - rad):int(yy) + rad, max(0, int(xx) - rad):int(xx) + rad] * (1 - al)
                        + np.array(YELLOW, np.float32) * al)
            foot = pad[y0 - iy:y1 - iy, x0 - ix:x1 - ix, 3:4] > 0
            c[y0:y1, x0:x1] = np.where(foot, under, c[y0:y1, x0:x1])
            paste(c, pad, ix, iy, a)
            title = ov.get(f"text_{key}", ov.get("text"))
            if title:
                tl = label_img(title, None, int(size * 0.42), "navy")
                paste(c, tl, ed.W / 2 - tl.shape[1] / 2, y - tl.shape[0] - 6, a)
        e.O(pk.Fn(f0, f1, draw))
    elif kind == "inputs":
        # the controller buttons held on the shown frame, from the trace's input column, under a title
        key = fmt.replace('x', '_')
        size = ov.get(f"size_{key}", ov.get("size", 40))
        def draw(c, f, o, ed, pos=pos, ov=ov, size=size, key=key):
            sh = ed.shot_at(f)
            if not isinstance(sh, Seg):
                return
            tr = trace_data(spec)
            row = sh.src(sh.cl[0][1], f) - tr["base"]
            bits = tr["inputs"](row)
            strip = input_strip(bits, size)
            words = ov.get(f"text_{key}", ov.get("text", "CONTROLLER INPUT"))
            a = clamp((f - o.f0) / 8) * clamp((o.f1 - f) / 8)
            x, y = pos
            if not words:                                  # strip only (9:16, between the panels)
                if x == "centre":
                    x = ed.W / 2 - strip.shape[1] / 2
                elif x < 0:
                    x = ed.W + x - strip.shape[1]
                paste(c, strip, x, y, a)
                return
            title = label_img(words, None, int(size * 0.62), "navy")
            w = max(strip.shape[1], title.shape[1])
            if x == "centre":
                x = ed.W / 2 - w / 2
            paste(c, title, x + (w - title.shape[1]) / 2, y, a)
            paste(c, strip, x + (w - strip.shape[1]) / 2, y + title.shape[0] + 6, a)
        e.O(pk.Fn(f0, f1, draw))
    elif kind == "counter":
        # the source frame number of the segment on screen (both panels of a comparison share it)
        def draw(c, f, o, ed, pos=pos, ov=ov):
            sh = ed.shot_at(f)
            if not isinstance(sh, Seg):
                return
            n = sh.src(sh.cl[0][1], f)
            img = label_img(f"{ov.get('text', 'FRAME')} {n:,}", None,
                            ov.get(f"size_{fmt.replace('x', '_')}", ov.get("size", 40)), ov.get("colour", "navy"))
            a = clamp((f - o.f0) / 8) * clamp((o.f1 - f) / 8)
            x, y = pos
            if x == "centre":
                x = ed.W / 2 - img.shape[1] / 2
            elif x < 0:
                x = ed.W + x - img.shape[1]
            paste(c, img, x, y, a)
        e.O(pk.Fn(f0, f1, draw))


@lru_cache(maxsize=512)
def label_img(title, sub=None, size=44, colour="yellow", mono=False):
    """A panel label: leaning plate (yellow / red / navy) with display type, and an optional sub line."""
    fg, bg = {"yellow": (INK, YELLOW), "red": (WHITE, RED), "navy": (WHITE, (20, 32, 92)),
              "blue": (WHITE, BLUE)}[colour]
    t = T(title, size, fg, DISPLAY_I, stroke=0, shadow=0)
    parts = [t]
    if sub:
        parts.append(text(sub, SUB_I, int(size * 0.62), fg))
    w = max(p.shape[1] for p in parts) + int(size * 0.9)
    h = sum(p.shape[0] for p in parts) - (8 if sub else 0) + int(size * 0.12)
    out = np.zeros((h, w + int(LEAN * h) + 4, 4), np.float32)
    over(out, slab(w, h, bg), 0, 0)
    y = int(size * 0.06)
    for p in parts:
        over(out, p, int(size * 0.45) + int(LEAN * h * 0.5), y)
        y += p.shape[0] - 10
    return out


# ------------------------------------------------------------------------------------------ files

def stub(spec, fmt):
    """The promo_kit edit file for one day and format (promo_kit's render workers import it)."""
    w = work_dir(spec) / fmt
    w.mkdir(parents=True, exist_ok=True)
    path = w / "edit.py"
    path.write_text(f'''# generated by house_style.py; do not edit (edit {spec["_path"]} instead)
import sys
sys.path.insert(0, {str(HERE)!r})
from house_style import build_day
EDIT = dict(bpm={spec["music"]["bpm"]!r}, first={spec["music"].get("first", 0.0)!r}, fps=60,
            size={(1920, 1080) if fmt == "16x9" else (1080, 1920)!r}, out={str(w / "raw.mp4")!r}, work={str(w)!r})


def build(e):
    return build_day(e, {spec["_path"]!r}, {fmt!r})
''')
    return path


def prepare(spec_path):
    spec = load_spec(spec_path)
    p = plan(spec)
    guard(spec, p)
    extract(spec, p)
    return spec, p


def load(spec_path, fmt):
    spec, p = prepare(spec_path)
    e = pk.load_edit(stub(spec, fmt))
    return spec, e


def ffjson(args):
    r = subprocess.run(args, capture_output=True, text=True)
    return r


def loudness(path):
    """Integrated loudness (LUFS) and true peak (dBTP) by ffmpeg ebur128."""
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-af", "ebur128=peak=true",
                        "-f", "null", "-"], capture_output=True, text=True)
    s = r.stderr[r.stderr.rfind("Summary:"):]
    i = float(re.search(r"I:\s+(-?[\d.]+) LUFS", s).group(1))
    tp = float(re.search(r"Peak:\s+(-?[\d.inf]+) dBFS", s).group(1))
    lra = float(re.search(r"LRA:\s+(-?[\d.]+) LU", s).group(1))
    return i, tp, lra


def mix_audio(edit):
    """Sum the house bed and scheduled effects linearly, with headroom for promo_kit's PCM writer."""
    spf = SR // edit.fps
    samples = edit.end() * spf
    out = np.zeros((samples + SR, 2), np.float32)

    def add(wav, frame, gain, length, src=0.0, fade_in=0.0, fade_out=0.05):
        a = read_wav(wav)[int(src * SR):]
        if length is not None:
            a = a[:int(length * SR)]
        start = frame * spf
        if start < 0:
            a, start = a[-start:], 0
        a = a[:max(0, len(out) - start)].copy()
        fin = min(len(a), int(fade_in * SR))
        fout = min(len(a), int(fade_out * SR))
        if fin:
            a[:fin] *= np.linspace(0, 1, fin)[:, None]
        if fout:
            a[-fout:] *= np.linspace(1, 0, fout)[:, None]
        out[start:start + len(a)] += a * gain

    for wav, frame, gain, src, length, fin, fout in edit.beds:
        add(wav, frame, gain, length, src, fin, fout)
    for frame, wav, gain, length in edit.sfx:
        add(wav, frame, gain, length)
    mix = out[:samples]
    peak = float(np.max(np.abs(mix), initial=0.0))
    if peak > 0.9:
        mix *= 0.9 / peak
    return mix


def master_audio(spec, raw_wav, out_wav, target=-15.0, ceiling=-1.5):
    """Uniform gain to the loudness target, then a 4x-oversampled limiter only if the true peak
    would pass the ceiling; measured again after. Returns the measurements."""
    i, tp, _ = loudness(raw_wav)
    gain = target - i
    chain = [f"volume={gain:.3f}dB"]
    linear = spec.get("linear_audio", False)
    # Reserve room for the resampler and AAC. The linear mix has its hot cues trimmed
    # before mastering and needs a shallower limit than the legacy, already saturated mix.
    margin = 0.5 if linear else 1.3
    if tp + gain > ceiling - (margin if linear else 0.6):
        lim = 10 ** ((ceiling - margin) / 20)
        limiter = f"alimiter=limit={lim:.4f}:attack=2:release=60:level=false"
        if linear:
            limiter += ":latency=true"
        chain += ["aresample=192000", limiter, "aresample=48000"]
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(raw_wav), "-af", ",".join(chain), "-ar", "48000",
                    "-c:a", "pcm_s16le", str(out_wav)], check=True)
    i2, tp2, lra2 = loudness(out_wav)
    return dict(raw_i=i, raw_tp=tp, gain_db=round(gain, 2), limiter=len(chain) > 1, i=i2, tp=tp2, lra=lra2)


def render(spec_path, fmts):
    import multiprocessing
    multiprocessing.set_start_method("fork", force=True)
    spec, p = prepare(spec_path)
    wd = work_dir(spec)
    report = {}
    for fmt in fmts:
        e = pk.load_edit(stub(spec, fmt))
        for w in e.check():
            print(f"[{fmt}] check:", w)
        print(f"[{fmt}] pacing:", e.pacing()[0], flush=True)
        if spec.get("linear_audio", False):
            e.mix = lambda: mix_audio(e)
        e.render(workers=int(os.environ.get("HS_WORKERS", spec.get("workers", 8))), crf=spec.get("crf", 16))
        raw_wav = Path(e.work) / "promo-audio.wav"
        fin_wav = Path(e.work) / "master.wav"
        meas = master_audio(spec, raw_wav, fin_wav, spec.get("lufs", -15.0), spec.get("true_peak", -1.5))
        out = spec.get(f"out_{fmt}", "")
        tmp = wd / f"{day_tag(spec)}-{fmt}.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(Path(e.work) / "promo-video.mp4"), "-i", str(fin_wav),
                        "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-ar", "48000",
                        "-movflags", "+faststart", "-metadata", (f"title=OpenGGF advent bonus: {spec['feature']}" if spec.get("bonus") else f"title=OpenGGF advent day {spec['day']}: {spec['feature']}"),
                        "-shortest", str(tmp)], check=True)
        i3, tp3, lra3 = loudness(tmp)
        meas.update(aac_i=i3, aac_tp=tp3, aac_lra=lra3)
        report[fmt] = dict(file=str(tmp), deliver=str(out), frames=e.end(), seconds=e.end() / 60, audio=meas)
        print(f"[{fmt}] {tmp}: {e.end() / 60:.2f}s audio {meas}", flush=True)
    (wd / "render.json").write_text(json.dumps(report, indent=2))
    return report


# ------------------------------------------------------------------------------------------- QC

def cut_frames(e):
    """Output frames where the picture changes source: shot starts and card boundaries."""
    cuts = sorted({s.f0 for s in e.shots[1:]})
    return cuts


def cuts_sheets(spec_path, fmt):
    spec, e = load(spec_path, fmt)
    out = work_dir(spec) / "qc" / f"cuts-{fmt}"
    out.mkdir(parents=True, exist_ok=True)
    from PIL import ImageDraw as D
    paths = []
    points = sorted(set(cut_frames(e)) | {e.end() - 20})
    for cf in points:
        fs = list(range(max(0, cf - 6), min(e.end(), cf + 9)))
        tw = 384 if fmt == "16x9" else 216
        th = 216 if fmt == "16x9" else 384
        cols = 5
        sheet = Image.new("RGB", (tw * cols, th * ((len(fs) + cols - 1) // cols)))
        for k, f in enumerate(fs):
            im = Image.fromarray(e.render_frame(f)).resize((tw, th), Image.BILINEAR)
            D.Draw(im).text((4, 2), f"{f}{' CUT' if f == cf else ''}", fill="yellow")
            sheet.paste(im, ((k % cols) * tw, (k // cols) * th))
        p = out / f"cut-{cf:05d}.png"
        sheet.save(p)
        paths.append(p)
    print("\n".join(str(p) for p in paths))
    return paths


def click_scan(wav, times, fps=60, win_ms=20):
    """Per cut: the largest sample-to-sample step and high-band energy within +-win_ms of the cut,
    against the same measures over the surrounding second. A splice click shows as a step or HF
    burst well above its neighbourhood."""
    a = read_wav(wav).mean(axis=1)
    hp = np.diff(a, prepend=a[0])
    hp = hp - np.convolve(hp, np.ones(8) / 8, mode="same")
    rows = []
    for t in times:
        c = int(t * SR)
        w = int(win_ms / 1000 * SR)
        lo, hi = max(0, c - SR // 2), min(len(a), c + SR // 2)
        near = slice(max(0, c - w), min(len(a), c + w))
        hf_near = float(np.sqrt((hp[near] ** 2).mean()))
        # neighbourhood: 20 ms windows across the second, excluding the cut window
        wins = [float(np.sqrt((hp[s:s + 2 * w] ** 2).mean())) for s in range(lo, hi - 2 * w, w)
                if not (s < near.stop and s + 2 * w > near.start)]
        med = float(np.median(wins)) if wins else 1e-9
        p95 = float(np.percentile(wins, 95)) if wins else 1e-9
        step = float(np.abs(np.diff(a[near])).max())
        steps = float(np.percentile(np.abs(np.diff(a[lo:hi])), 99.9))
        rows.append(dict(t=round(t, 3), hf_ratio_median=round(hf_near / max(med, 1e-9), 2),
                         hf_ratio_p95=round(hf_near / max(p95, 1e-9), 2), step=round(step, 4),
                         step_p999=round(steps, 4)))
    return rows


def qc(spec_path):
    spec = load_spec(spec_path)
    wd = work_dir(spec)
    rep = json.loads((wd / "render.json").read_text())
    out = wd / "qc"
    out.mkdir(parents=True, exist_ok=True)
    res = {}
    for fmt, r in rep.items():
        f = Path(r["file"])
        dec = subprocess.run(["ffmpeg", "-v", "error", "-xerror", "-i", str(f), "-f", "null", "-"],
                             capture_output=True, text=True)
        pr = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                                        "format=duration:stream=codec_name,width,height,r_frame_rate,sample_rate,channels,nb_frames",
                                        "-of", "json", str(f)], capture_output=True, text=True).stdout)
        i, tp, lra = loudness(f)
        e = pk.load_edit(stub(spec, fmt))
        cuts = [c / 60 for c in cut_frames(e)]
        # decode the AAC for the click scan
        wav = out / f"decoded-{fmt}.wav"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(f), "-vn", "-ac", "2", "-ar", "48000", str(wav)], check=True)
        clicks = click_scan(wav, cuts + [s[0] / 60 for s in e.sfx])
        sheet = out / f"sheet-{fmt}.png"
        tw, th = (384, 216) if fmt == "16x9" else (216, 384)
        cols = 8 if fmt == "16x9" else 12
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(f), "-vf",
                        f"fps=2,scale={tw}:{th},tile={cols}x{math.ceil(r['seconds'] * 2 / cols)}", "-frames:v", "1",
                        str(sheet)], check=True)
        res[fmt] = dict(decode_ok=dec.returncode == 0 and not dec.stderr.strip(), decode_err=dec.stderr.strip()[:500],
                        probe=pr, lufs=i, true_peak=tp, lra=lra, clicks=clicks, sheet=str(sheet))
        worst = max(clicks, key=lambda c: c["hf_ratio_p95"]) if clicks else None
        print(f"[{fmt}] decode_ok={res[fmt]['decode_ok']} dur={pr['format']['duration']} I={i} LUFS TP={tp} dBTP "
              f"LRA={lra}; worst cut HF/p95 {worst}")
    (out / "qc.json").write_text(json.dumps(res, indent=2))
    return res


def main(argv):
    if len(argv) < 3:
        print(__doc__)
        return 2
    cmd, spec_path = argv[1], argv[2]
    if cmd == "render":
        fmts = [argv[3]] if len(argv) > 3 else ["16x9", "9x16"]
        render(spec_path, fmts)
    elif cmd == "sheet":
        fmt = argv[3]
        step = int(argv[4]) if len(argv) > 4 else 30
        spec, e = load(spec_path, fmt)
        for w in e.check():
            print("check:", w)
        print("pacing:", e.pacing()[0])
        p = work_dir(spec) / "qc"
        p.mkdir(parents=True, exist_ok=True)
        fs = list(range(0, e.end(), step))
        tw, th = (384, 216) if fmt == "16x9" else (216, 384)
        cols = 6 if fmt == "16x9" else 10
        sheet = Image.new("RGB", (tw * cols, th * math.ceil(len(fs) / cols)))
        from PIL import ImageDraw as D
        for k, f in enumerate(fs):
            im = Image.fromarray(e.render_frame(f)).resize((tw, th), Image.BILINEAR)
            D.Draw(im).text((4, 2), f"{f} {f / 60:.2f}s", fill="yellow")
            sheet.paste(im, ((k % cols) * tw, (k // cols) * th))
        out = p / f"preview-{fmt}.png"
        sheet.save(out)
        print(out)
    elif cmd == "frames":
        fmt = argv[3]
        spec, e = load(spec_path, fmt)
        p = work_dir(spec) / "frames" / fmt
        p.mkdir(parents=True, exist_ok=True)
        for a in argv[4:]:
            out = p / f"frame-{int(a):05d}.png"
            Image.fromarray(e.render_frame(int(a))).save(out)
            print(out)
    elif cmd == "cuts":
        cuts_sheets(spec_path, argv[3])
    elif cmd == "qc":
        qc(spec_path)
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.modules.setdefault("house_style", sys.modules[__name__])
    sys.exit(main(sys.argv))
