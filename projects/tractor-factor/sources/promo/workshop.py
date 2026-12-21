"""Screen grammar and native 60 Hz picture reader for the farm safety film.
Roadworthy, OpenGGF-Media. Pixel boundaries are area covered at the destination scale.
Inputs stay in a private media root. Set GAME to the pinned OpenGGF worktree.
"""

import math
import os
import sys
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(os.environ["GAME"]) / "tools/media"))
from promo_kit import (
    Beats,
    BitmapFont,
    back,
    clamp,
    ease_in,
    ease_out,
    font_path,
    smooth,
)

from survey import data

cv2.setNumThreads(1)
ROOT = Path(__file__).resolve().parent
ART = ROOT / "art"
W, H = 1920, 1080
SIZE = W, H
FPS = 60
# The render is serviced at 60 Hz. 24 song ticks per beat and $BE tempo, checked against DAC.
clock = Beats(60 * 60 * 190 / (24 * 256), 0, 60)
b = clock.bf
NAVY = (6, 14, 51)
DARK = (12, 30, 84)
COBALT = (27, 71, 195)
GOLD = (255, 214, 77)
WHITE = (255, 255, 255)
VANILLA = (255, 246, 204)
SKY = (108, 221, 255)
RED = (231, 34, 59)
WINE = (116, 17, 49)
MINT = (106, 255, 173)
# Exact S2 title-card capture. The black shadow and grey bevel are part of the tiles.
BLUECARD = (36, 73, 219)
YELCARD = (255, 255, 0)
REDCARD = (255, 0, 0)
BEVEL = {"1": (0, 0, 0), "6": WHITE, "7": (182, 182, 182), "8": (146, 146, 146)}
NN = Image.Resampling.NEAREST
BOX = Image.Resampling.BOX
LZ = Image.Resampling.LANCZOS
BC = Image.Resampling.BICUBIC


def at(a, b, t):
    return a + (b - a) * clamp(t)


def mix(a, b, t):
    return tuple(round(at(x, y, t)) for x, y in zip(a, b))


def size(w, h):
    return (max(1, round(w)), max(1, round(h)))


def blank(w, h, col=None):
    return Image.new("RGBA", size(w, h), col)


def rect(im, x, y, w, h, fill):
    if w > 0.1 and h > 0.1:
        ImageDraw.Draw(im).rectangle((round(x), round(y), round(x + w) - 1, round(y + h) - 1), fill=fill)


def poly(im, pts, col):
    ImageDraw.Draw(im).polygon([(round(x), round(y)) for x, y in pts], fill=col)


def paste(c, im, x, y, alpha=1, center=False):
    if alpha <= 0:
        return
    if center:
        x -= im.width / 2
        y -= im.height / 2
    p = round(x), round(y)
    if alpha < 0.999:
        m = (im.getchannel("A") if im.mode == "RGBA" else Image.new("L", im.size, 255)).point(
            lambda v: v * alpha
        )
        c.paste(im, p, m)
    elif im.mode == "RGBA" and c.mode == "RGBA":
        c.alpha_composite(im, p)
    else:
        c.paste(im, p, im if im.mode == "RGBA" else None)


def centre(c, im, x, y, a=1):
    paste(c, im, x, y, a, True)


def scaled(im, k, filter=NN):
    if abs(k - 1) < 1e-5:
        return im
    return im.resize(size(im.width * k, im.height * k), filter)


def slammed(im, t, lim=1.75, settle=11):
    if t >= settle:
        return im
    return scaled(im, 1 + (lim - 1) * (1 - clamp(t / settle)) ** 3, BC)


@lru_cache(maxsize=75)
def load(fn):
    with Image.open(ART / f"{fn}.png") as i:
        return i.convert("RGBA")


@lru_cache(maxsize=44)
def sprite(name, k=1):
    return scaled(load(name), k)


@lru_cache(maxsize=1)
def alphabet():
    return BitmapFont(ART / "alphabet.txt", space=8)


@lru_cache(maxsize=36)
def title(s, k):
    a = alphabet().render(s, scale=k, fill=WHITE, shades=BEVEL, outline=None, drop=None)
    im = Image.fromarray(a.astype("uint8"))
    return im.crop(im.getbbox())


@lru_cache(maxsize=47)
def face(role, px):
    return ImageFont.truetype(str(font_path(role)), round(px))


@lru_cache(maxsize=135)
def typepiece(s, px, ink=WHITE, role="title_it", stroke=0, shadow=0, line=NAVY):
    f = face(role, px)
    box = f.getbbox(s, stroke_width=stroke)
    out = blank(box[2] - box[0] + shadow + 8, box[3] - box[1] + shadow + 8)
    d = ImageDraw.Draw(out)
    if shadow:
        d.text(
            (4 - box[0] + shadow, 4 - box[1] + shadow),
            s,
            font=f,
            fill=line,
            stroke_width=stroke,
            stroke_fill=line,
        )
    d.text((4 - box[0], 4 - box[1]), s, font=f, fill=ink, stroke_width=stroke, stroke_fill=line)
    return out.crop(out.getbbox())


def word(c, x, y, s, px, ink=WHITE, role="title_it", stroke=0, shadow=0, opacity=1):
    centre(c, typepiece(s, px, ink, role, stroke, shadow), x, y, opacity)


def ellipse(c, x, y, rx, ry, col):
    ImageDraw.Draw(c).ellipse((round(x - rx), round(y - ry), round(x + rx), round(y + ry)), fill=col)


@lru_cache(maxsize=14)
def rows(name):
    return data(name)


@lru_cache(maxsize=10)
def tape(name):
    clip = cv2.VideoCapture(
        str(ROOT / "takes" / name / "film.mkv"), cv2.CAP_FFMPEG, [cv2.CAP_PROP_N_THREADS, 1]
    )
    assert clip.isOpened() and clip.get(cv2.CAP_PROP_FPS) == 60, name
    return clip


@lru_cache(maxsize=9)
def frame(name, i):
    r = tape(name)
    position = round(r.get(1))
    if position != i:
        if 0 < i - position < 7:
            for _ in range(i - position):
                r.grab()
        else:
            r.set(1, i)
    ok, im = r.read()
    if not ok or round(r.get(1)) != i + 1:
        raise IndexError((name, i, r.get(1)))
    return cv2.cvtColor(im, cv2.COLOR_BGR2RGB)


def grid(n, x, zoom):
    # Map each destination pixel to exactly covered source texels. At >1x scale only the
    # single boundary of two adjacent texels can cross it. This also avoids subpixel crawl.
    u = (np.arange(n, dtype=np.float32) + 0.5) / float(zoom) + float(x)
    return np.floor(u) - np.clip(0.5 - (u % 1) * zoom, 0, 0.5) + np.clip(0.5 - (1 - u % 1) * zoom, 0, 0.5)


@lru_cache(maxsize=4)
def staticmap(w, h, x, y, k):
    return np.meshgrid(grid(w, x, k), grid(h, y, k))


def window(im, x, y, n, w=W, h=H):
    """Square native pixels. n is the visible width in game coordinates."""
    k = max(w / n, w / im.shape[1], h / im.shape[0])
    u = clamp(x - w * 0.5 / k, 0, im.shape[1] - w / k)
    v = clamp(y - h * 0.5 / k, 0, im.shape[0] - h / k)
    if k > 1 and abs(k - round(k)) < 1e-6 and u == int(u) and v == int(v) and w % k == 0 and h % k == 0:
        d = im[int(v) : int(v + h / k), int(u) : int(u + w / k)]
        return Image.fromarray(cv2.resize(d, (w, h), interpolation=cv2.INTER_NEAREST))
    if w == W and h == H and n >= 398 and abs(x - 200) < 0.01 and abs(y - 112) < 0.01:
        mx, my = staticmap(w, h, u, v, k)
    else:
        mx, my = np.meshgrid(grid(w, u, k), grid(h, v, k))
    return Image.fromarray(cv2.remap(im, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE))


def full(name, i):
    return window(frame(name, i), 200.0, 112.0, 400.0)


def view(name, i, x, y, n, w=W, h=H):
    return window(frame(name, i), x, y, n, w, h)


@lru_cache(maxsize=12)
def tag(s, px, fill=GOLD, ink=NAVY):
    t = typepiece(s, px, ink)
    w = t.width + px * 1.45
    h = t.height + px * 0.54
    im = blank(w + 6, h + 8)
    for dx, dy, col in ((3, 7, NAVY), (0, 0, fill)):
        poly(im, [(dx + h * 0.29, dy), (dx + w, dy), (dx + w - h * 0.29, h + dy), (dx, h + dy)], col)
    centre(im, t, w / 2, h / 2)
    return im


def plate(c, t, duration, main, sub, x=90, y=744, k=5, subpx=47):
    """A red sawtooth drops, title sweeps in on the native blue, rule slides underneath."""
    if not 0 <= t < duration:
        return
    head = title(main, k)
    small = typepiece(sub, subpx, NAVY, "title_it") if sub else None
    sh = small.height + 24 if small else 0
    hh = head.height + 44
    w = max(head.width + 84, (small.width + 55 if small else 0))
    x += round((W - x + 90) * ease_in((t - duration + 9) / 9))
    layer = blank(w + 130, hh + sh + 50)
    left, top = 65, 19
    u = ease_out((t - 2) / 13)
    if u > 0:
        exitx = round(w * u)
        poly(
            layer,
            [(left, top), (left + exitx + 31, top), (left + exitx, top + hh), (left, top + hh)],
            BLUECARD,
        )
        dx = (1 - back((t - 4) / 14, 1.05)) * 180
        paste(layer, head, left + 35 + dx, top + 22, clamp((t - 4) / 8))
    if small and t > 8:
        sw = small.width + 63
        off = round((1 - ease_out((t - 8) / 12)) * 190)
        top2 = top + hh
        strip = blank(sw + 21, sh)
        poly(strip, [(0, 0), (sw + 20, 0), (sw, sh), (0, sh)], YELCARD)
        centre(strip, small, sw / 2, sh / 2, clamp((t - 11) / 7))
        paste(layer, strip, left + off, top2, clamp((t - 8) / 6))
    height = hh + sh + 26
    a = round((1 - back(t / 11, 1.15)) * height)
    tab = blank(66, height)
    poly(
        tab,
        [(0, 0), (44, 0)]
        + [(60 if j % 2 else 44, j * height / 18) for j in range(1, 19)]
        + [(0, height)],
        REDCARD,
    )
    paste(layer, tab, 11, 5 - a)
    paste(c, layer, x - left, y - top)


def hazard(c, x, y, w, h, base=GOLD, dark=NAVY, pitch=None, phase=0):
    if pitch is None:
        pitch = round(h * 1.75)
    im = Image.new("RGB", size(w, h), base)
    for j in range(-2 * pitch + int(phase) % pitch, int(w) + h, pitch):
        poly(im, [(j, 0), (j + pitch / 2, 0), (j + pitch / 2 - h * 0.57, h), (j - h * 0.57, h)], dark)
    paste(c, im, x, y)


@lru_cache(maxsize=18)
def stamp(s, col=RED, sz=94, angle=8):
    txt = typepiece(s, sz, WHITE, "title")
    body = blank(txt.width + 72, txt.height + 58)
    w, h = body.size
    for inset, fill in ((0, NAVY), (5, col), (11, WHITE), (16, col)):
        rect(body, inset, inset, w - 2 * inset, h - 2 * inset, fill)
    centre(body, txt, w / 2, h / 2 - 2)
    return body.rotate(angle, BC, expand=True)


def mark(c, t, duration, s, x, y, col=RED, sz=94, angle=8):
    if not 0 <= t < duration:
        return
    body = stamp(s, col, sz, angle)
    if t < 6:
        body = scaled(body, 1 + 1.2 * (1 - t / 6) ** 3, BC)
    centre(
        c,
        body,
        x + round(4 * math.sin(3 * t) * clamp((10 - t) / 6)),
        y,
        clamp(t / 2) * clamp((duration - t) / 6),
    )


def shine(img, at, width):
    w, h = img.size
    mask = Image.new("L", (w, h))
    poly(
        mask,
        [
            (at - width + h * 0.25, 0),
            (at + width + h * 0.25, 0),
            (at + width - h * 0.25, h),
            (at - width - h * 0.25, h),
        ],
        136,
    )
    out = img.copy()
    out.paste(WHITE, (0, 0, w, h), mask)
    out.putalpha(img.getchannel("A"))
    return out


def flash(img, t, dur=10, peak=0.78):
    if 0 <= t < dur:
        return Image.blend(img, Image.new("RGB", img.size, WHITE), peak * (1 - t / dur) ** 2)
    return img


def wipe(old, new, u, colour=GOLD):
    if u <= 0:
        return old
    if u >= 1:
        return new
    x = (W + 660) * smooth(u) - 325
    band = 84
    mask = Image.new("L", SIZE)

    def sweep(target, shift, col):
        poly(target, [(-550, 0), (x + 125 + shift, 0), (x - 125 + shift, H), (-550, H)], col)

    sweep(mask, -band * 1.48, 255)
    img = old.copy()
    for shift, col in ((1.45, NAVY), (1.34, REDCARD), (0.61, YELCARD), (-0.31, BLUECARD)):
        sweep(img, band * shift, col)
    img.paste(new, (0, 0), mask)
    return img
