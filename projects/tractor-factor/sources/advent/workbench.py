"""Ink, slanted bands, the label from Roadworthy? and an integer-pixel film reader.

The palette and type match the OpenGGF calendar. All the sprites in this
edit come from the engine's original product shoot or the actual recordings.
The title flares, controller, dial, label and rubber stamps are editorial.
SPDX-License-Identifier: GPL-3.0-only
"""

import math
import os
import subprocess
from functools import lru_cache
from io import BytesIO
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from timeline import ROAD, WORK, ranges

BRAND = Path(os.environ["BRAND"])
FONTS = Path(os.environ["FONTS"])
ART = ROAD / "art"
SIZE = {"16x9": (1920, 1080), "9x16": (1080, 1920)}
GOLD, RED, BLUE = (255, 210, 31), (224, 32, 32), (22, 56, 184)
INK, SHADE, PAPER = (14, 20, 52), (1, 4, 28), (238, 244, 255)
DEEP, LIGHT = (9, 14, 46), (14, 24, 74)
CYAN, SKY, WHITE = (90, 218, 255), (134, 188, 255), (255, 255, 255)
MINT = (128, 255, 201)
ITALIC = "FiraSansExtraCondensed-BlackItalic"
UPRIGHT = "FiraSansExtraCondensed-Black"
BODY = "FiraSans-Bold"
NN, BOX, LZ, BC = (
    Image.Resampling.NEAREST,
    Image.Resampling.BOX,
    Image.Resampling.LANCZOS,
    Image.Resampling.BICUBIC,
)
BINS = ranges()


def unit(x):
    return max(0.0, min(1.0, x))


def smooth(x):
    t = unit(x)
    return t * t * (3 - 2 * t)


def out(x):
    return 1 - (1 - unit(x)) ** 3


def spring(x, bounce=1.35):
    t = unit(x) - 1
    return 1 + t * t * ((bounce + 1) * t + bounce)


def lerp(a, b, u):
    return a + (b - a) * unit(u)


def layer(w, h, col=None):
    return Image.new("RGBA", (round(w), round(h)), col)


def place(dst, src, x, y, f=1.0, centre=False):
    if f <= 0:
        return
    if centre:
        x, y = x - src.width * 0.5, y - src.height * 0.5
    x, y = round(x), round(y)
    if x >= dst.width or y >= dst.height or x + src.width <= 0 or y + src.height <= 0:
        return
    if f < 1:
        src = src.convert("RGBA")
        src.putalpha(src.getchannel("A").point(lambda v: round(v * f)))
    if src.mode == "RGBA":
        if dst.mode == "RGBA":
            dst.alpha_composite(src, (x, y))
        else:
            dst.paste(src, (x, y), src)
    else:
        dst.paste(src, (x, y))


def centre(dst, src, x, y, f=1):
    place(dst, src, x, y, f, True)


def scale(im, z, filt=NN):
    if z == 1:
        return im
    return im.resize((max(1, round(z * im.width)), max(1, round(z * im.height))), filt)


def fit(im, w, h, filt=LZ, up=True):
    z = min(w / im.width, h / im.height)
    return scale(im, z if up else min(1, z), filt)


def tilt(im, angle):
    return im.rotate(angle, expand=True, resample=BC)


def emboss(im, d=8, colour=SHADE):
    skin = layer(im.width + 2 * d, im.height + 3 * d)
    stamp = layer(*im.size, colour)
    stamp.putalpha(im.getchannel("A"))
    place(skin, stamp, round(1.65 * d), round(2.3 * d))
    place(skin, im, d, d)
    return skin


@lru_cache(128)
def font(family, height):
    return ImageFont.truetype(str(FONTS / (family + ".ttf")), height)


@lru_cache(768)
def typeface(s, px, colour=WHITE, family=ITALIC, stroke=-1, shadow=-1, spacing=0, edge=INK):
    assert px > 0 and s
    p = font(family, px)
    sw = round(px / 17) if stroke < 0 else stroke
    sh = round(px / 13) if shadow < 0 else shadow
    im = layer(p.getlength(s) + 2 * px + abs(spacing) * len(s), px * 2.5 + 12)
    d = ImageDraw.Draw(im)

    def write(x, y, fg, strk):
        if not spacing:
            d.text((x, y), s, font=p, fill=fg, stroke_width=sw, stroke_fill=strk)
        else:
            for c in s:
                d.text((x, y), c, font=p, fill=fg, stroke_width=sw, stroke_fill=strk)
                x += p.getlength(c) + spacing

    if sh:
        for t in (0.45, 1):
            write(px + round(sh * 0.8 * t), px // 2 + round(sh * t), SHADE, SHADE)
    write(px, px // 2, colour, edge)
    return im.crop(im.getbbox())


@lru_cache(400)
def text(s, px, colour=WHITE, w=5000, family=ITALIC, plain=False, spacing=0):
    a = typeface(s, px, colour, family, 0 if plain else -1, 0 if plain else -1, spacing)
    return fit(a, w, px * 2, LZ, False)


@lru_cache(96)
def plate(w, h, fill=GOLD, rake=0.22):
    # Coverage across one destination pixel gives clean sloping edges.
    m = math.ceil(abs(rake) * h)
    y = np.arange(h, dtype=np.float32)[:, None] + 0.5
    x = np.arange(w + m, dtype=np.float32)[None, :] + 0.5
    u = x - ((h - y) * rake if rake >= 0 else -rake * y)
    a = layer(w + m, h, fill[:3])
    a.putalpha(
        Image.fromarray(
            np.rint(
                np.minimum(np.clip(u + 0.5, 0, 1), np.clip(w - u + 0.5, 0, 1))
                * (fill[3] if len(fill) == 4 else 255)
            ).astype("u1")
        )
    )
    return a


@lru_cache(128)
def tag(s, px, fill=GOLD, ink=INK, tab=True, padding=1.0):
    glyph = text(s, px, ink, plain=True)
    h = round(px * 1.13)
    t = round(px * 0.34) if tab else 0
    rect = plate(round(glyph.width + px * 0.96 * padding), h, fill)
    q = layer(t + rect.width + 6, h + 7)
    if tab:
        place(q, plate(t + 15, h, RED), 0, 0)
    place(q, rect, t, 0)
    centre(q, glyph, rect.width / 2 + t, h / 2 - 1)
    return emboss(q.crop(q.getbbox()), max(3, px // 14))


@lru_cache(16)
def stripes(w, h):
    im = Image.new("RGB", (w + 128, h), DEEP)
    d = ImageDraw.Draw(im)
    for x in range(-128, w + 128 + round(0.6 * h), 128):
        x2 = x - round(0.6 * h)
        d.polygon([(x, 0), (x + 64, 0), (x2 + 64, h), (x2, h)], LIGHT)
    return im


def back(size, f):
    w, h = size
    u = (2 * f) % 128
    return stripes(w, h).crop((u, 0, u + w, h))


@lru_cache(8)
def flare(w, h, cx, cy):
    # A printer's halftone and sunburst, as on the campaign's later bonuses.
    y, x = np.ogrid[:h, :w]
    u = (x - cx).astype("f")
    v = (y - cy).astype("f")
    d = np.sqrt(u * u + v * v) / (0.86 * max(w, h))
    ray = 0.12 * np.maximum(0, np.cos(np.arctan2(v, u) * 19)) ** 3
    light = np.clip(0.96 - 1.23 * d + ray, 0, 1)
    dots = (x % 16 - 8) ** 2 + (y % 16 - 8) ** 2 < (5 * np.clip(d * 1.7, 0.3, 1)) ** 2
    light = np.clip(light - 0.13 * dots, 0, 1)
    return Image.fromarray(
        np.stack(
            [np.rint(a + (b - a) * light).astype("u1") for a, b in zip((5, 12, 49), (28, 102, 220))],
            axis=2,
        )
    )


def streaks(c, t, pad=50):
    w, h = c.size
    d = ImageDraw.Draw(c)
    for i, (col, ln, thick) in enumerate([(GOLD, 337, 7), (WHITE, 236, 5), (CYAN, 152, 4)]):
        phase = round(28 * math.sin(t / 25 + i) + ln)
        y = pad + i * 16
        d.line((0, y, phase, y), col, thick)
        d.line((w - phase, h - y, w, h - y), col, thick)


def shine(c, x, y, r):
    if r < 2:
        return
    d = ImageDraw.Draw(c)
    for i, col in [(1, GOLD), (0.66, WHITE)]:
        a = round(r * i)
        b = round(0.16 * a)
        d.polygon(
            [
                (x, y - a),
                (x + b, y - b),
                (x + a, y),
                (x + b, y + b),
                (x, y + a),
                (x - b, y + b),
                (x - a, y),
                (x - b, y - b),
            ],
            col,
        )


@lru_cache(96)
def stamp(s, px, angle=8, fill=RED):
    txt = text(s, px, WHITE, plain=True)
    w = txt.width + round(px * 0.86)
    h = txt.height + round(px * 0.52)
    im = layer(w, h)
    d = ImageDraw.Draw(im)
    for inset, col in [(0, SHADE), (7, WHITE), (12, fill), (21, WHITE), (24, fill)]:
        d.rounded_rectangle(
            (inset, inset, w - 1 - inset, h - 1 - inset), max(1, 12 - inset // 2), fill=col
        )
    centre(im, txt, w / 2, h / 2 - 2)
    return tilt(emboss(im, 7), angle)


@lru_cache(8)
def label(scale100=100):
    # The packing sign in Roadworthy?, including its four bolts.
    im = layer(542, 410)
    d = ImageDraw.Draw(im)
    for k, col in [
        (0, INK),
        (8, (183, 104, 7)),
        (12, (255, 248, 183)),
        (17, GOLD),
        (28, INK),
        (38, GOLD),
    ]:
        d.rounded_rectangle((k, k, 541 - k, 409 - k), max(6, 33 - k), fill=col)
    for x in (196, 346):
        d.polygon(
            [
                (x, 52),
                (x + 69, 130),
                (x + 30, 130),
                (x + 30, 220),
                (x - 30, 220),
                (x - 30, 130),
                (x - 69, 130),
            ],
            INK,
        )
    d.rectangle((110, 233, 432, 246), fill=INK)
    centre(im, text("THIS WAY UP", 86, INK, 429, UPRIGHT, True), 271, 307)
    for x in (62, 480):
        for y in (62, 346):
            d.ellipse((x - 11, y - 11, x + 11, y + 11), INK)
            d.ellipse((x - 8, y - 10, x + 8, y + 6), (255, 246, 202))
            d.line((x - 5, y + 2, x + 4, y - 6), INK, width=4)
    return scale(emboss(im, 10), scale100 / 100, LZ)


@lru_cache(512)
def art(name, trim=False):
    with Image.open(ART / (name + ".png")) as src:
        im = src.convert("RGBA")
    return im.crop(im.getbbox()) if trim else im


@lru_cache(1)
def duck_icon():
    # Only the duck. Exclude the four rows of mounting hardware when
    # enlarging it outside the parts menu.
    im = art("part-5", True)
    assert im.size == (12, 12)
    return im.crop((0, 0, 12, 8))


@lru_cache(8)
def avatar(d):
    return Image.open(BRAND / "openggf-avatar-circle-1024.png").convert("RGBA").resize((d, d), LZ)


@lru_cache(8)
def wordmark(w):
    buf = (BRAND / "openggf-wordmark.svg").read_text().replace("#0c32a4", "#0e1434")
    data = subprocess.check_output(["rsvg-convert", "-w", str(3 * w)], input=buf.encode())
    im = Image.open(BytesIO(data)).convert("RGBA")
    a = im.crop(im.getbbox())
    return scale(a, w / a.width, LZ)


@lru_cache(16)
def tape(name):
    a, z = BINS[name]
    src = WORK / (name + ".rgb")
    width = src.stat().st_size // ((z - a) * 224 * 3)
    assert width in (320, 400)
    return np.memmap(src, mode="r", dtype="u1", shape=(z - a, 224, width, 3))


def frame(name, i):
    a, z = BINS[name]
    assert a <= i < z, (name, i, a, z)
    return Image.fromarray(tape(name)[i - a])


def window(im, w, h, cx, cy, visible, bounds=None):
    """A square-pixel lens. Constant integer enlargement uses exact texels.

    A moving lens uses a narrow area transition between enlarged pixels. A
    native pixel stays flat until less than one output pixel from its edge.
    The inset is wholly within the film, never an out-of-bounds colour.
    """
    left, t, r, b = bounds or (0, 0, *im.size)
    zoom = max(w / visible, w / (r - left), h / (b - t))
    x = max(left, min(cx - w / (2 * zoom), r - w / zoom))
    y = max(t, min(cy - h / (2 * zoom), b - h / zoom))
    if abs(zoom - round(zoom)) < 1e-6 and round(zoom) > 0:
        m = round(zoom)
        dw, dh = math.ceil(w / m), math.ceil(h / m)
        x1, y1 = round(x), round(y)
        return im.crop((x1, y1, x1 + dw, y1 + dh)).resize((dw * m, dh * m), NN).crop((0, 0, w, h))
    # Expand to large flat texels, then integrate at the destination grid.
    m = math.ceil(zoom * 2)
    u, v = math.floor(x), math.floor(y)
    x2, y2 = math.ceil(x + w / zoom), math.ceil(y + h / zoom)
    roi = im.crop((u, v, x2, y2)).resize(((x2 - u) * m, (y2 - v) * m), NN)
    return roi.resize(
        (w, h),
        BOX,
        box=(
            (x - u) * m,
            (y - v) * m,
            min((x - u + w / zoom) * m, roi.width),
            min((y - v + h / zoom) * m, roi.height),
        ),
    )


def bezel(c, im, x, y, width=7):
    d = ImageDraw.Draw(c)
    w, h = im.size
    d.rectangle((x - width - 5, y - width - 5, x + w + width + 6, y + h + width + 8), SHADE)
    d.rectangle((x - width, y - width, x + w + width - 1, y + h + width - 1), RED)
    d.rectangle((x - width, y - width, x + w + width - 1, y - 1), GOLD)
    d.rectangle((x, y + h, x + w - 1, y + h + width - 1), INK)
    place(c, im, x, y)


def cold(im, t, n):
    if t < 0:
        return im
    if t >= n - 1:
        return Image.new("RGB", im.size)
    # Match the engine's screen fade (FadeManager.renderBlackFade).
    # Reverse-subtract each uniform independently. A red pixel reaching zero
    # early must never advance its green or blue clock.
    span = (n - 1) // 3
    assert n == 3 * span + 1 and span > 0
    amounts = [round(255 * unit(t / span - ch)) for ch in range(3)]
    return im.point([max(0, pixel - k) for k in amounts for pixel in range(256)])


def bands(old, new, t, duration=14, peel=False):
    w, h = old.size
    pos = unit((t + 0.5) / duration)
    angle = 0.22 if peel else 0.42
    extra = angle * h / 2
    x = lerp(-extra - 15, w + extra + 252, smooth(pos))
    edge = round(x + extra)
    bottom = round(x - extra)
    c = old.copy()
    mask = Image.new("L", (w, h))
    ImageDraw.Draw(mask).polygon([(0, 0), (edge, 0), (bottom, h), (0, h)], 255)
    c.paste(new, (0, 0), mask)
    d = ImageDraw.Draw(c)
    for a, z, k in [(0, 64, BLUE), (64, 112, GOLD), (112, 198, RED), (198, 226, WHITE)]:
        d.polygon([(edge - a, 0), (edge - z, 0), (bottom - z, h), (bottom - a, h)], k)
    return c
