"""TRACTOR FACTOR   /   Roadworthy?   •   A farm safety film for OpenGGF.

Audience   People who liked Sonic on the Mega Drive and have strong opinions on tyre safety.
Form       Hosted gameplay through the packaged build. The parts catalogue is an editorial product
           demonstration using the mod's own shed renderer. The tractor and its rider are never reanimated.
Promise    Collect rings, build a deeply irresponsible tractor and get it past Knuckles.
Proof      Live tyre angle drives a rotating shipping label. Ring five summons the mechanic. The spanner,
           the approval, a duck chosen on the parts screen and its first quack stay in the recorded order.
           Four act cameras show the reach of the one tour. The signpost and inspector disagree.
Hero       The wheels come off. In the opener those same wheels make it round the loop.
Sound      Hill Top through the engine, 111.33 BPM. Genuine effects with level music off. Clear a hole
           for the duck, drop the band for the inspection and leave both of the horn's dying notes intact.
Palette    Native title blue #2449db, yellow #ffff00, red #ff0000 and the mod's near-black #100e26.
Type       S2 title tiles on the native blue, the mod's enamel badge and Fira Compressed for editorial signs.
Close      OpenGGF animated master, the farm at dusk, status and source. No version prerequisites.
Reference  Slay the Robotnik's musical sections and moving comparisons, Putt-Putt's flying tabs.
           A literal packaging sign beats a spoken explanation. The real results card sets up the gag.
"""

import math
import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageOps

from workshop import (
    BC,
    BLUECARD,
    DARK,
    GOLD,
    LZ,
    MINT,
    NAVY,
    NN,
    RED,
    SIZE,
    VANILLA,
    WHITE,
    WINE,
    H,
    W,
    at,
    b,
    back,
    blank,
    centre,
    clamp,
    ease_in,
    ease_out,
    ellipse,
    flash,
    frame,
    full,
    hazard,
    load,
    mark,
    mix,
    paste,
    plate,
    poly,
    rect,
    rows,
    scaled,
    shine,
    size,
    slammed,
    smooth,
    sprite,
    tag,
    typepiece,
    view,
    window,
    wipe,
    word,
)


@dataclass(frozen=True)
class Take:
    start: int
    end: int
    name: str
    clip: str
    src: int
    proof: str
    transition: str = "cut"

    def local(self, f):
        return f - self.start

    def source(self, f):
        return self.src + self.local(f)

    @property
    def length(self):
        return self.end - self.start


# Working beat sheet. Each row maps [start,end) into an unbroken 60 Hz source.
# A match cut changes the lens but leaves every source frame and audio sample in sequence.
HERO = ("bare", 2124)
SHOT = [
    Take(
        0,
        b(8),
        "thisWayUp",
        *HERO,
        "An honest shipping label, slaved to the grounded angle through one whole loop.",
    ),
    Take(
        b(8),
        b(16),
        "brand",
        "orchard",
        12,
        "Title slams down over the moving sunset. The film number replaces the press prompt.",
        "slam",
    ),
    Take(
        b(16),
        b(28),
        "service",
        "palm",
        421,
        "Five actual pickups, one call-out, one corn drill and the vertical exit.",
        "wipe",
    ),
    Take(
        b(28),
        b(40),
        "horn",
        "double",
        1625,
        "The selector moves to Emergency duck. Tails fits it. The horn answers.",
        "wipe",
    ),
]


def progress(t, duration, start=12, end=9):
    return min(ease_out(t / start), ease_out((duration - t) / end))


def shade(c, top, reach, strength=180):
    a = np.linspace(1, 0, reach) ** 1.55
    if not top:
        a = a[::-1]
    layer = Image.new("RGB", (W, reach), NAVY)
    mask = Image.fromarray((a[:, None] * strength).astype("uint8")).resize((W, reach), NN)
    c.paste(layer, (0, 0 if top else H - reach), mask)


@lru_cache(maxsize=1)
def label():
    # Twin black arrows and enamel bolt heads like the signs on a packing crate.
    yel = (255, 213, 52)
    body = blank(542, 410)
    d = ImageDraw.Draw(body)
    for inset, col in [
        (0, NAVY),
        (8, (188, 101, 9)),
        (12, (255, 246, 174)),
        (17, yel),
        (28, NAVY),
        (38, yel),
    ]:
        d.rounded_rectangle((inset, inset, 541 - inset, 409 - inset), radius=max(6, 33 - inset), fill=col)
    for x in (196, 346):
        poly(
            body,
            [
                (x, 52),
                (x + 69, 130),
                (x + 30, 130),
                (x + 30, 220),
                (x - 30, 220),
                (x - 30, 130),
                (x - 69, 130),
            ],
            NAVY,
        )
    rect(body, 110, 233, 322, 14, NAVY)
    word(body, 271, 307, "THIS WAY UP", 86, NAVY, "title")
    for x in (62, 480):
        for y in (62, 346):
            ellipse(body, x, y, 11, 11, NAVY)
            ellipse(body, x, y - 2, 8, 8, VANILLA)
            d.line((x - 5, y + 2, x + 4, y - 6), NAVY, width=4)
    return body


@lru_cache(maxsize=72)
def rotated_label(angle):
    return label().rotate(-angle * 360 / 256, resample=BC, expand=True)


def thisWayUp(s, f):
    t = s.local(f)
    i = s.source(f)
    a = rows(s.clip)[i]
    # The cart stays to the right of the yellow sign. Keep the native HUD entirely out of this close-up.
    cx = a["sx"] - 24.0
    width = 186 + 16 * smooth(t / 65) - 15 * (1 - clamp((t - 164) / 17)) ** 2 * (t >= 164)
    c = view(s.clip, i, cx, max(110.0, a["sy"] + 9.0), width)
    if t < 188:
        y = H * 0.48
        dx = -795 * (1 - back((t + 6) / 14, 1.3)) - 790 * ease_in((t - 178) / 10)
        x = 415 + dx
        item = rotated_label(a["angle"])
        centre(c, item, x, y)
    if t >= 188:
        mark(c, t - 188, 67, "PASS", 422, 504, (7, 138, 83), 150, 9)
    return c


@lru_cache(maxsize=1)
def banner():
    body = blank(W, 204)
    rect(body, 0, 0, W, 204, NAVY)
    hazard(body, 0, 0, W, 19)
    mark = Image.open(Path(os.environ["MEDIA"]) / "projects/brand/kit/openggf-wordmark-2400.png").convert(
        "RGBA"
    )
    mark = mark.resize(size(416, 416 * mark.height / mark.width), LZ)
    t = typepiece("FARM SAFETY FILM", 81, WHITE, "title_it")
    h = typepiece("No. 01", 72, NAVY, "title_it")
    total = mark.width + t.width + h.width + 172
    x = (W - total) // 2
    centre(body, mark, x + mark.width * 0.5, 110)
    x += mark.width + 63
    centre(body, t, x + t.width / 2, 110)
    x += t.width + 38
    poly(body, [(x + 19, 64), (x + h.width + 74, 64), (x + h.width + 52, 154), (x, 154)], GOLD)
    centre(body, h, x + h.width / 2 + 36, 110)
    return body


def brand(s, f):
    t = s.local(f)
    i = s.source(f)
    # Move the menu prompt below the crop and use a separate editorial strap.
    src = frame(s.clip, i)[:188]
    ww = 400.0 - 112 * (1 - clamp(t / 24)) ** 3
    c = Image.new("RGB", SIZE, NAVY)
    c.paste(window(src, 200.0, 94.0, ww, W, 902))
    y = 898
    bar = banner()
    c.paste(bar, (0, y + round(205 * (1 - back((t - 11) / 17, 1.28)))))
    return flash(c, t, 14, 0.93)


def service(s, f):
    i = s.source(f)
    t = s.local(f)
    if 628 <= i < 694:
        # Tight on the spanner. A straight optical cut avoids dragging the timer through the subject.
        x = 162 + 43 * smooth((i - 667) / 28)
        y = 148 - 39 * smooth((i - 674) / 21)
        n = 189 + 6 * smooth(t / 155) - 14 * (1 - clamp((i - 652) / 15)) ** 2 * (i >= 652)
        c = view(s.clip, i, x, y, n)
        mark(c, i - 662, 32, "APPROVED", 1528, 797, (0, 131, 78), 96, 8)
        return c
    c = full(s.clip, i)
    if t < 148:
        plate(c, t - 6, 141, "RING FOR SERVICE", "FIRST VISIT AT FIVE RINGS", x=118, y=750, k=5)
    return c


@lru_cache(maxsize=1)
def duck_plate():
    out = blank(377, 377)
    for r, col in ((186, NAVY), (178, WHITE), (169, GOLD), (157, WINE), (146, NAVY), (138, BLUECARD)):
        ellipse(out, 188, 188, r, r, col)
    im = load("part-5")
    pix = im.crop(im.getbbox())
    centre(out, scaled(pix, 18), 188, 186)
    return out


def pencil(c, t):
    # Grease pencil over the live selection. Never cover either price or the controller hints.
    count = round(155 * ease_out(t / 33))
    if count < 2:
        return
    pos = []
    # A little overlap on the second pass makes the line feel hand-drawn.
    for j in range(count):
        v = -2.35 + 7.58 * j / 154
        x = (317 + 5 * math.sin(v * 3) + j * 0.072) * math.cos(v)
        y = (152 + 4 * math.sin(v * 4) + j * 0.046) * math.sin(v)
        pos.append((round((373 + x) * 2), round((202 + y - x * 0.05) * 2)))
    area = blank(1480, 802)
    d = ImageDraw.Draw(area)
    for width, colour in ((38, NAVY), (30, WHITE), (19, RED)):
        d.line(pos, fill=colour, width=width, joint="curve")
        ellipse(area, *pos[-1], width // 2, width // 2, colour)
    paste(c, area.resize((740, 401), LZ), 930, 72, clamp((74 - t) / 6))


def horn(s, f):
    t = s.local(f)
    i = s.source(f)
    if 1862 <= i < 1951:
        # Follow the rider's rise, keeping the mechanic and both axles in the shot.
        y = 125 - 16 * smooth((i - 1894) / 18)
        c = view(s.clip, i, 191.0, y, 204.0) if i < 1904 else full(s.clip, i)
        if i >= 1885:
            a = i - 1885
            u = back(a / 13, 1.25)
            x = 336 - 550 * (1 - u)
            y = 508 + round(870 * ease_in((i - 1940) / 11))
            centre(c, duck_plate(), x, y)
            if 1897 <= i < 1920:
                for j in range(3):
                    k = (i - 1897 - j * 3) / 15
                    if not 0 <= k <= 1:
                        continue
                    r = 215 + round(k * 94)
                    d = ImageDraw.Draw(c)
                    for w, color in [(29, NAVY), (15, GOLD)]:
                        d.arc((round(x - r), y - r, round(x + r), y + r), -29, 29, fill=color, width=w)
            mark(c, i - 1898, 48, "PASS", x + 45, y + 218, (7, 138, 83), 82, 9)
        return c
    c = full(s.clip, i)
    if 1788 <= i < 1862:
        pencil(c, i - 1788)
    if t < 127:
        plate(c, t - 5, 119, "TEST THE HORN", "A STANDARD SAFETY CHECK", x=118, y=748, k=5)
    return c


# One choice doubles the stable. This is a product illustration, not a mod menu.
PAIRS = (
    ("Corn drill", "Hay blender"),
    ("Jet kettle", "Bee booster"),
    ("Disco biscuit", "Emergency duck"),
    ("Jam cannon", "Muck spreader"),
    ("Windmill", "Helicopter hen"),
    ("Orbital cow", "Flying pig"),
)
MASK = 54
LATCH = [b(41 + i) - b(40) for i in range(6)]


@lru_cache(maxsize=1)
def partsback():
    # A blue workshop manual. Paper grid and alignment crosses stay behind the machine.
    im = Image.new("RGB", (W, H), NAVY)
    for y in range(H):
        rect(im, 0, y, W, 1, mix((14, 46, 143), (10, 18, 68), y / H))
    d = ImageDraw.Draw(im)
    for y in range(0, H + 72, 72):
        d.line([(0, y), (W, y)], (30, 63, 141), width=2)
    for x in range(0, W + 72, 72):
        d.line([(x, 0), (x, H)], (30, 63, 141), width=2)
    for x in range(0, W + 144, 144):
        for y in range(0, H + 144, 144):
            d.line([(x - 7, y), (x + 7, y)], (54, 94, 174), width=2)
            d.line([(x, y - 7), (x, y + 7)], (54, 94, 174), width=2)
    for inset, wid in ((112, 3), (134, 1)):
        d.arc(
            (1320 - 350 - inset, 618 - 350 - inset, 1320 + 350 + inset, 618 + 350 + inset),
            -170,
            170,
            (45, 82, 159),
            width=wid,
        )
    for k in range(96):
        rad = k * math.pi / 48
        dx, dy = math.cos(rad), math.sin(rad)
        n = 18 if k % 4 == 0 else 6
        d.line(
            [(1320 + dx * 452, 618 + dy * 452), (1320 + dx * (452 - n), 618 + dy * (452 - n))],
            (67, 116, 195),
            width=3,
        )
    return im


@lru_cache(maxsize=64)
def item(n, i, state):
    icon = load("part-" + str(n * 2 + i))
    icon = icon.crop(icon.getbbox())
    w, h = 360, 164
    im = blank(w, h)
    co = (56, 100, 189) if state < 1 else GOLD
    for m, col in [(0, NAVY), (5, co), (11, (15, 37, 103) if state < 1 else (44, 80, 206))]:
        poly(im, [(19 + m, m), (w - m - 1, m), (w - m - 20, h - 1 - m), (m, h - 1 - m)], col)
    icon = scaled(icon, min(8, 252 // icon.width, 88 // icon.height))
    centre(im, icon, w / 2, 60)
    word(im, w / 2 - 4, 124, PAIRS[n][i].upper(), 43, GOLD if state > 0 else WHITE, "title_it")
    if state == 1:
        poly(im, [(283, 4), (355, 4), (347, 70)], GOLD)
        ImageDraw.Draw(im).line([(315, 24), (325, 34), (341, 13)], NAVY, width=7, joint="curve")
    if state < 0:
        layer = Image.new("RGBA", im.size, NAVY + (255,))
        layer.putalpha(im.getchannel("A"))
        im = Image.blend(im, layer, 0.52)
    return im


@lru_cache(maxsize=32)
def digit(n):
    im = blank(140, 172)
    for margin, col in [(0, (6, 20, 60)), (5, (154, 180, 222)), (10, NAVY), (16, (20, 39, 91))]:
        rect(im, margin, margin, 140 - 2 * margin, 172 - 2 * margin, col)
    word(im, 69, 86, str(n), 162, WHITE, "title")
    rect(im, 10, 86, 120, 3, NAVY)
    return im


def meter(c, x, y, value, old, u):
    for j in range(2):
        p = 10 if j == 0 else 1
        n = value // p % 10
        prev = old // p % 10
        body = digit(n)
        if u < 1 and n != prev:
            body = body.copy()
            sl = blank(106, 138, NAVY)
            yf = round(ease_out(u) * 138)
            paste(sl, digit(prev).crop((17, 17, 123, 155)), 0, -yf)
            paste(sl, digit(n).crop((17, 17, 123, 155)), 0, 138 - yf)
            paste(body, sl, 17, 17)
        centre(c, body, x + 143 * j - 71, y)


def catalogue(s, f):
    t = s.local(f)
    c = partsback().copy()
    fitted = sum(t >= a for a in LATCH)
    elapsed = t - LATCH[fitted - 1] if fitted else 99
    # Place the six rows as actual pairs. The first couple snap closed, then the eye can follow the rest.
    for slot in range(6):
        dy = slot % 3
        dx = slot // 3
        u = back((t + 8 - slot * 3) / 17, 1.2)
        if u <= 0:
            continue
        dt = t - LATCH[slot]
        select = (MASK >> slot) & 1
        # Two alternatives in one rotating tile. Spin through the unused one before the ratchet bites.
        j = select if dt >= 0 else 1 - select if dt >= -17 else ((t // 22 + slot) & 1)
        cell = item(slot, j, int(dt >= 0))
        if 0 <= dt <= 12:
            cell = scaled(cell, 1 + 0.095 * (1 - clamp(dt / 12)) ** 2, BC)
        if -5 <= dt < 0:
            cell = cell.resize((cell.width, round(cell.height * (0.43 + 0.57 * (-dt / 5)))), BC)
        centre(c, cell, 268 + 384 * dx - round(960 * (1 - u)), 385 + 193 * dy)
    plate(
        c,
        t + 3,
        s.length + 45,
        "OPTIONAL EXTRAS",
        "SIX SLOTS   /   TWO CHOICES EACH",
        x=115,
        y=80,
        k=4,
        subpx=49,
    )
    # Native model bounces, sheds jam and turns its wheels. Keep tyre bottoms on the drum.
    cx = 1340 + round(910 * (1 - back((t + 6) / 23, 1.08)))
    cy = 688 + round(15 * math.sin(elapsed * 0.64) * clamp(1 - elapsed / 10))
    shadow = blank(915, 90)
    ellipse(shadow, 457, 44, 408, 30, (3, 10, 38, 190))
    centre(c, shadow, cx, 878)
    hazard(c, 839, 895, 991, 23, pitch=74, phase=-t * 7)
    rect(c, 839, 886, 991, 10, (212, 233, 245))
    centre(c, sprite(f"turntable/t{fitted}-{t % 96}", 10), cx, cy)
    meter(c, 1352, 132, 1 << fitted, 1 << max(0, fitted - 1), clamp(elapsed / 11))
    word(
        c,
        1672,
        126,
        "BUILDS" if fitted > 1 or (fitted and elapsed >= 5) else "BUILD",
        98,
        GOLD,
        "title_it",
        5,
        6,
    )
    # Rubber-stamp cameo sets up the real inspector at the end.
    mark(c, t - (b(48) - b(40)), b(52) - b(48) + 7, "WARRANTY VOID", 466, 798, RED, 95, 9)
    return c


SHOT.append(
    Take(
        b(40),
        b(52),
        "catalogue",
        "studio",
        0,
        "A real preview model gains six successive parts. Two choices in each slot give 64 builds.",
        "wipe",
    )
)

# The brass dial is driven by Garage.turn, the same grounded turn integral as the bonus.
CIRCLE = 1796


@lru_cache(maxsize=72)
def gauge(units, award):
    im = blank(454, 452)
    x = 227
    y = 216
    for r, col in (
        (209, NAVY),
        (199, (171, 84, 18)),
        (193, GOLD),
        (182, VANILLA),
        (176, NAVY),
        (163, DARK),
    ):
        ellipse(im, x, y, r, r, col)
    d = ImageDraw.Draw(im)
    for n in range(48):
        v = math.pi / 2 - n * (2 * math.pi / 48)
        a = math.cos(v)
        u = math.sin(v)
        inner = 131 if n % 4 == 0 else 146
        d.line(
            [(x + a * inner, y + u * inner), (x + 160 * a, y + 160 * u)],
            fill=WHITE if n % 4 == 0 else (75, 118, 195),
            width=6,
        )
    if units:
        d.arc(
            (x - 170, y - 170, x + 170, y + 170),
            90 - 360 * units / 256,
            90,
            MINT if award else GOLD,
            width=22,
        )
    if not award:
        v = math.pi / 2 - units * math.pi / 128
        a = math.cos(v)
        u = math.sin(v)
        poly(
            im,
            [
                (x + u * 16, y - a * 16),
                (x + 150 * a, y + 150 * u),
                (x - u * 16, y + a * 16),
                (x - a * 53, y - u * 53),
            ],
            RED,
        )
        ellipse(im, x, y, 32, 32, NAVY)
        ellipse(im, x, y, 22, 22, GOLD)
        ellipse(im, x - 5, y - 6, 9, 9, VANILLA)
    else:
        word(im, x, y - 6, "+" + str(award), 161, GOLD, "title_it", 4, 5)
    centre(im, tag("RINGS" if award else "CROP CIRCLE", 57, MINT if award else GOLD), 227, 394)
    return im


def circles(s, f):
    t = s.local(f)
    i = s.source(f)
    c = full(s.clip, i)
    a = rows(s.clip)[i]
    bonus = 0
    if i < CIRCLE:
        u = max(0, -a["turn"]) if i >= 1729 else 0
    else:
        u = 256
        hit = rows(s.clip)[CIRCLE]
        bonus = hit["rings"] - rows(s.clip)[CIRCLE - 1]["rings"]
    scale = 1 + 0.15 * (1 - clamp((i - CIRCLE) / 11)) ** 2 if bonus else 1
    pos = 1617 + round(715 * (1 - back((t - 6) / 17, 1.12)) + 630 * ease_in((t - s.length + 14) / 11))
    centre(c, scaled(gauge(u, bonus), scale, BC), pos, 761)
    return c


# A single route assembled from the installed library. Cuts between simultaneous
# views are labelled by their sources. Only the top-left take supplies effects.
TOUR = [
    ("SONIC 1", "croft", 820, 0),
    ("SONIC 2", "factory", 452, 12),
    ("SONIC 3 & KNUCKLES", "island", 346, 24),
    ("SONIC CD", "stars", 404, 36),
]


@lru_cache(maxsize=20)
def stable_y(name, i0, until):
    q = np.array([a["sy"] % 2048 for a in rows(name)[i0:until]], dtype=float)
    # A symmetric camera window keeps jumps readable while avoiding a one-frame cut at a wrap.
    filt = np.hanning(15)
    filt /= filt.sum()
    return np.convolve(np.pad(q, 7, "edge"), filt, "valid")


def quartet(s, f):
    t = s.local(f)
    c = Image.new("RGB", SIZE, NAVY)
    for j, (wording, name, i0, appear) in enumerate(TOUR):
        local = t - appear
        if local < 0:
            continue
        # Horizontal native HUD margins are inside all four screens. Crop vertically below them.
        i = i0 + local
        sx = rows(name)[i]["sx"]
        sy = stable_y(name, i0, i0 + s.length + 28)[local]
        left = 0 if j % 2 == 0 else 966
        upper = 0 if j < 2 else 546
        cy = sy + (-3 if j < 2 else 1)
        width = (176, 202, 199, 201)[j]
        min_y = 35 if j == 0 else 55
        cy = clamp(cy, min_y + 267 * width / 954, (221 if j != 3 else 191) - 267 * width / 954)
        pane = view(name, i, sx + (19 if j == 0 else 2), cy, width, 954, 534)
        y = upper + round((1 - back(local / 17, 1.0)) * (-600 if j < 2 else 600))
        if y != upper:
            hazard(c, left, y + 524 if j < 2 else y - 18, 954, 28, phase=-t * 5)
        paste(c, pane, left, y)
        # Keep all the labels on the outside corners, clear of the centre banner and of Sonic.
        label = tag(wording, 66, fill=GOLD)
        xf = left + (50 + label.width / 2 if j == 2 else 902 - label.width / 2)
        dy = 1 - ease_out((local - 8) / 13)
        if j < 2:
            yy = 79 - 179 * dy
        else:
            yy = 444 + 179 * dy
        centre(c, label, xf, y + yy)
    u = t - (b(63) - b(60))
    if u >= 0:
        text = tag("ONE WORLD TOUR     /     87 STOPS", 82, BLUECARD, WHITE)
        dx = (W + 250) * (ease_in((t - s.length + 13) / 10) - (1 - back(u / 18, 1.01)))
        centre(c, text, 960 + dx, 540)
    return c


SHOT.extend(
    [
        Take(
            b(52),
            b(60),
            "circles",
            "spring",
            1650,
            "The signed ground turn closes a Green Hill loop. A level five Crop Circle awards five rings.",
            "wipe",
        ),
        Take(
            b(60),
            b(68),
            "quartet",
            "croft",
            820,
            "Green Hill, Chemical Plant, Angel Island and Stardust Speedway. Four games in one World Tour.",
            "grid",
        ),
    ]
)


# The third rule is increasingly hard to follow. The edit follows, and then loses, the field.
@lru_cache(maxsize=1)
def field_sign():
    plate = blank(403, 219)
    for inset, col in ((0, NAVY), (7, WHITE), (13, NAVY), (22, GOLD)):
        poly(
            plate,
            [(40 + inset, inset), (400 - inset, inset), (362 - inset, 132 - inset), (inset, 132 - inset)],
            col,
        )
    word(plate, 200, 64, "THE FIELD", 78, NAVY, "title_it")
    for offset, col in ((0, NAVY), (10, WHITE), (17, GOLD)):
        poly(
            plate,
            [(123 + offset, 126 + offset // 3), (279 - offset, 126 + offset // 3), (201, 216 - offset)],
            col,
        )
    return plate


def snow(s, f):
    t = s.local(f)
    i = s.source(f)
    # The snow course wraps at 2048 world pixels. Optical framing stays in screen coordinates.
    c = full(s.clip, i)
    plate(c, t - 10, s.length - 39, "STAY IN THE FIELD", "", x=120, y=826, k=5)
    return c


def flight(s, f):
    t = s.local(f)
    i = s.source(f)
    # Start tight enough to hide the biplane, then reveal what the tractor is standing on.
    u = smooth((t - 23) / 51)
    c = view(s.clip, i, 178 - 17 * u, 122 + 17 * u, 102 + 182 * u)
    # The sign takes a dive out of frame after the last ring clears the cab.
    start = 108
    if t >= start:
        dy = -470 * (1 - back((t - start) / 16, 1.38)) + 750 * ease_in((t - start - 94) / 31)
        centre(c, field_sign(), 1535, 591 + dy)
    return c


def leader(c, x1, y1, x2, y2, u):
    for w, col in ((19, NAVY), (9, WHITE)):
        draw = ImageDraw.Draw(c)
        draw.line((x1, y1, at(x1, x2, u), at(y1, y2, u)), fill=col, width=w)


def orbit(s, f):
    t = s.local(f)
    i = s.source(f)
    # No camera replacement in the source. The location pin and its leader are editorial.
    z = smooth((t - 78) / 126)
    c = view(s.clip, i, 169 + 8 * z, 131 - 19 * z, 277 - 67 * z)
    if t >= 19:
        x = 465 - 2.7 * (t - 19)
        # The horizon is full of flying rock. Keep the farmer's little patch within sight.
        x = clamp(x, 212, 600)
        y = 849 + 21 * math.sin((t - 19) / 19.0)
        y += round(499 * ease_in((t - 218) / 29))
        r = round(32 + 17 * (1 - clamp((t - 19) / 22)))
        for q, col in ((r + 7, NAVY), (r, WHITE), (r - 9, GOLD), (r - 16, NAVY)):
            ellipse(c, x, y, q, q, col)
        a = clamp((t - 19) / 12)
        leader(c, x + 12, y - 12, x + 138, y - 156, a)
        if t >= 30:
            u = ease_out((t - 30) / 11)
            leader(c, x + 138, y - 156, x + 266, y - 156, u)
            label = tag("THE FIELD", 82)
            centre(c, label, x + 258 + label.width / 2 + 65 * (1 - u), y - 156, u)
    return c


# Signpost, judgement, retest. One Green Hill run on both sides of the editorial ellipses.
# One extra beat for the empty tractor, still at 60 game frames per second.
ROSETTE = 2631  # Green Hill source frame at the cut to the results card
YARD = b(108)
RESET = YARD + 183
CREDIT = RESET + 192
TAG = CREDIT + 454
TOTAL = TAG + 71


def finish(s, f):
    i = s.source(f)
    # A second lens, on the same frame clock. Keep all scoreboard typography off the insert.
    if 2421 <= i < ROSETTE:
        track = 9568 - rows(s.clip)[i]["camx"]
        # A 128 x 72 window lands on whole game pixels at 15x. Keep the foot of the post.
        return view(s.clip, i, track, 165.0, 203 - 75 * smooth((i - 2427) / 44))
    if i >= ROSETTE:
        return medal(s.clip, i)
    return full(s.clip, i)


def inspect(s, f):
    return full(s.clip, s.source(f))


def retest(s, f):
    c = full(s.clip, s.source(f))
    t = s.local(f)
    # Nobody has learnt anything. The actual new LV1 bar and bare tractor tell the other half.
    plate(c, t - 9, s.length - 27, "RETEST", "SAME TIME TOMORROW", x=120, y=747, k=6, subpx=58)
    return c


SHOT.extend(
    [
        Take(
            b(68),
            b(76),
            "snow",
            "chalet",
            399,
            "IceCap on the snowboard run. A straightforward instruction.",
            "wipe",
        ),
        Take(
            b(76),
            b(84),
            "flight",
            "plane",
            419,
            "The tyres are on the wing. The field is somewhere below.",
        ),
        Take(
            b(84),
            b(92),
            "orbit",
            "vacuum",
            826,
            "A Helicopter hen above the atmosphere. This will come up at inspection.",
        ),
        Take(
            b(92),
            YARD,
            "finish",
            "spring",
            2260,
            "The tractor gets the portrait. Hold for one extra beat before the game credits Sonic.",
            "wipe",
        ),
        Take(
            YARD,
            RESET,
            "inspect",
            "spring",
            3146,
            "Knuckles begs to differ. Both flat honks and the live verdict stay in.",
        ),
        Take(
            RESET,
            CREDIT,
            "retest",
            "spring",
            3561,
            "Green Hill Act 2, same driver back at level one.",
            "flash",
        ),
    ]
)


# Treat the actual, still-moving pass screen like the best-in-show rosette it deserves.
# From x=107..290, y=18..201 the circle clears the score, bonus, sign and title at rest
# without the edges of the corner counters. The original letters still fly through it.
@lru_cache(maxsize=1)
def ribbon():
    im = blank(700, 513)
    # Stacked enamel chevrons echo the stripes on Tractor Factor's own badge.
    for j in range(3):
        x = j * 100
        y = j * 145
        for d, ink in ((0, NAVY), (8, (121, 11, 64)), (18, RED), (27, (255, 115, 54)), (35, RED)):
            poly(
                im,
                [(x + d * 2, y + d), (706, y + d), (706, y + 160 - d), (x + 130 + d // 2, y + 160 - d)],
                ink,
            )
        poly(im, [(x + 40, y + 18), (700, y + 18), (700, y + 33), (x + 54, y + 33)], VANILLA)
        poly(im, [(x + 102, y + 94), (700, y + 94), (700, y + 133), (x + 137, y + 133)], (183, 29, 70))
    return im


@lru_cache(maxsize=1)
def medal_kit():
    # A 5x pixel-exact image sits behind a clean gold rim.
    m = blank(1064, 1064)
    for r, ink in (
        (530, NAVY),
        (518, (146, 70, 12)),
        (512, GOLD),
        (499, VANILLA),
        (493, GOLD),
        (480, (210, 112, 31)),
        (471, NAVY),
    ):
        ellipse(m, 532, 532, r, r, ink)
    for j in range(24):
        rad = (j + 0.5) * math.pi / 12
        x = 532 + 495 * math.sin(rad)
        y = 532 + 495 * math.cos(rad)
        ellipse(m, x, y + 2, 8, 8, (135, 65, 18))
        ellipse(m, x, y - 2, 7, 7, WHITE)
    mask = Image.new("L", (920, 920))
    ImageDraw.Draw(mask).ellipse((0, 0, 919, 919), 255)
    ground = Image.new("RGB", (W + 202, H), BLUECARD)
    for y in range(0, H + 100, 100):
        for x in range(-200, ground.width + 350, 200):
            k = x + ((y // 100) % 2) * 100 - y * 0.2
            poly(ground, [(k, y), (k + 100, y), (k + 80, y + 100), (k - 20, y + 100)], (32, 62, 195))
    return m, mask, ground, ribbon(), ImageOps.mirror(ribbon())


def sparkle(im, x, y, r):
    if r < 1:
        return
    for a, col in ((r * 1.24, NAVY), (r, WHITE)):
        d = a * 0.22
        poly(
            im,
            [
                (x, y - a),
                (x + d, y - d),
                (x + a, y),
                (x + d, y + d),
                (x, y + a),
                (x - d, y + d),
                (x - a, y),
                (x - d, y - d),
            ],
            col,
        )


def medal(name, i):
    t = i - ROSETTE
    m, mask, ground, wings, other = medal_kit()
    x = 200 - 2 * t % 200
    c = ground.crop((x, 0, x + W, H))
    off = round(600 * (1 - back((t - 7) / 18, 1.34)))
    paste(c, wings, 88 + off, 335)
    paste(c, other, W - 88 - off - other.width, 335)
    unit = m.copy()
    unit.paste(view(name, i, 199, 110, 184, 920, 920), (72, 72), mask)
    centre(c, slammed(unit, t, 1.6, 14), 960, 541)
    for j, (x, y) in enumerate(((549, 232), (1400, 761), (1291, 172), (604, 903))):
        dt = t - 38 - j * 27
        if 0 <= dt <= 29:
            sparkle(c, x, y, 78 * math.sin(math.pi * dt / 29) ** 2)
    return flash(c, t, 10, 0.62)


# Back to the mod's title colours. A pair of wheels comes through after the credits have started.
# Gravity is constant between bounces. Energy is lost on impact, rotation continues on the road.
WHEELS = ((45, 0, 7.15, 42, 138.0), (239, 4, 11.1, 33, 119.0))


def tyre_path(duration, height):
    spans = []
    start = 0
    while duration > 4:
        spans.append((start, duration, height))
        start += duration
        nxt = round(duration * 0.69)
        height *= (nxt / duration) ** 2
        duration = nxt
    return spans


def loose_wheel(c, t, offset, tyre, speed, duration, height):
    u = t - offset
    if u < 0:
        return
    x = round(-120 + speed * u)
    if x > W + 130:
        return
    lift = 0
    for start, d, high in tyre_path(duration, height):
        p = (u - start) / d
        if 0 <= p < 1:
            lift = round(4 * high * p * (1 - p))
            break
    radius = 60 if tyre == 0 else 40
    # Four original tread phases advance in proportion to distance travelled.
    part = int(16 * x / (math.pi * 2 * radius)) % 4
    scuff = blank(180, 34)
    ellipse(scuff, 90, 17, radius * 0.95, 12, (15, 15, 41, 175))
    centre(c, scuff, x, 809, 0.93 - 0.57 * lift / height)
    centre(c, sprite("wheel-" + str(tyre + part), 5), x, 807 - radius - lift)


@lru_cache(maxsize=1)
def dusk():
    scene = Image.new("RGB", (384, 216), (19, 40, 107))
    for k, col in (
        (27, (31, 56, 139)),
        (53, (44, 77, 166)),
        (84, (64, 97, 206)),
        (99, (125, 121, 229)),
        (113, (175, 143, 222)),
        (122, (226, 142, 191)),
        (131, (255, 160, 158)),
        (140, (255, 188, 130)),
        (149, (255, 223, 146)),
    ):
        rect(scene, 0, k, 384, 216 - k, col)
    return scene


@lru_cache(maxsize=1)
def footer():
    bg = blank(W, 239, NAVY)
    hazard(bg, 0, 0, W, 20, pitch=56)
    word(bg, 960, 87, "github.com/OpenGGF/OpenGGF", 86, WHITE, "title_it")
    word(
        bg,
        960,
        169,
        "OpenGGF 0.8 prerelease   •   Bring your own ROM or disc   •   Fan mod, unaffiliated with SEGA",
        42,
        GOLD,
        "body",
    )
    return bg


def credits(s, f):
    t = s.local(f)
    bg = dusk().copy()
    for k in range(23):
        x = (k * 137 + 13) % 384
        y = (k * k + 3 * k + 7) % 95
        rect(bg, x, y, 2, 2, WHITE if (k + t // 12) % 5 == 0 else (122, 162, 231))
    centre(bg, load("sun"), 304, 134 + t // 55)
    for x in range(-50 - (t // 5) % 119, 480, 119):
        centre(bg, load("cloud"), x, 108)
        centre(bg, sprite("cloud", 0.5), x + 44, 118)
    for x in range(-256 - (t // 20) % 256, 386, 256):
        centre(bg, load("skyline"), x + 128, 161)
    centre(bg, load("barn"), 61 - t // 17, 144)
    for x in range(-128 - (t // 5) % 128, 386, 128):
        centre(bg, load("lane"), x + 64, 161)
    c = bg.resize(SIZE, NN)
    for path in WHEELS:
        loose_wheel(c, t, *path)
    paste(c, footer(), 0, 841)
    intro = back(t / 16, 1.28)
    mark = load(f"brand/{min(453, t):03}")
    centre(c, scaled(mark, 0.87, LZ), 990, 114 - 273 * (1 - intro))
    y = 351 + round(165 * (1 - back((t - 4) / 16, 1.18)))
    logo = sprite("badge", 3)
    if 55 < t < 101 or 298 < t < 344:
        logo = shine(logo, round(-200 + ((t - 55 if t < 140 else t - 298) / 46) * 1350), 44)
    centre(c, logo, 960, y, clamp((t - 4) / 8))
    line = ["SIX UPGRADES.", "ONE INSPECTOR.", "ZERO ROAD TAX."]
    bits = [typepiece(s, 80, WHITE if j != 2 else GOLD, "title_it", 6, 7) for j, s in enumerate(line)]
    x = (W - sum(v.width for v in bits) - 64) * 0.5
    for j, piece in enumerate(bits):
        a = t - 22 - 24 * j
        if a >= 0:
            centre(c, piece, x + piece.width / 2, 557 + round((1 - back(a / 13, 1.1)) * 72), clamp(a / 6))
        x += piece.width + 32
    if t > s.length - 30:
        c = Image.blend(c, Image.new("RGB", SIZE), smooth((t - s.length + 30) / 26))
    return c


SHOT.append(
    Take(
        CREDIT,
        TAG,
        "credits",
        "studio",
        0,
        "The farm, both runaway wheels, the animated OpenGGF mark, status and source.",
        "wipe",
    )
)


def one(s, f):
    return globals()[s.name](s, f)


def render_frame(f):
    if not 0 <= f < TOTAL:
        raise IndexError(f)
    j = next(j for j, s in enumerate(SHOT) if f < s.end)
    s = SHOT[j]
    t = f - s.start
    c = one(s, f)
    if s.transition == "flash" and t < 12:
        return flash(c, t, 12, 0.71)
    if s.transition == "wipe" and t < 17:
        prev = SHOT[j - 1]
        return wipe(one(prev, f), c, t / 17)
    if s.transition == "grid" and t < 52:
        # The four panes arrive over a running, slightly darkened source rather than an empty canvas.
        bg = one(SHOT[j - 1], f)
        bg = Image.blend(bg, Image.new("RGB", SIZE, NAVY), 0.45 * smooth(t / 16))
        for k, (_, _, _, delay) in enumerate(TOUR):
            if t < delay:
                continue
            y = (0 if k < 2 else 546) + round(
                (1 - back((t - delay) / 17, 1.0)) * (-600 if k < 2 else 600)
            )
            x = 0 if k % 2 == 0 else 966
            top = max(0, y - (22 if k > 1 else 0))
            bottom = min(H, y + 534 + (22 if k < 2 else 0))
            if bottom > top:
                bg.paste(c.crop((x, top, x + 954, bottom)), (x, top))
        rect(bg, 954, 0, 12, 1080, NAVY)
        rect(bg, 0, 534, W, 12, NAVY)
        return bg
    return c


def duck(s, f):
    # One serviceable part survived. Wait through the black before it answers.
    t = s.local(f) - 10
    c = Image.new("RGB", SIZE)
    if 0 <= t < 48:
        part = load("part-5")
        bird = scaled(part.crop(part.getbbox()), 10)
        raised = round(20 * math.sin(math.pi * clamp(t / 15)))
        centre(c, bird, 960, 540 - raised, clamp((48 - t) / 9))
        for j in range(3):
            a = (t - j * 3) / 13
            if not 0 < a < 1:
                continue
            r = 84 + 23 * j + round(12 * a)
            ImageDraw.Draw(c).arc(
                (960 - r, 540 - raised - r, 960 + r, 540 - raised + r), -26, 14, fill=GOLD, width=8
            )
    return c


SHOT.append(Take(TAG, TOTAL, "duck", "studio", 0, "One part still works.", "cut"))
