"""Three cover concepts, composed for both screens. Keep all six for testing.

A uses an actual Emerald Hill frame. B and C use the original mod's part and
preview art on editorial halftone backdrops. Only the release wordmark is used
as a still. Never import a banner or a thumbnail containing the video platform UI.
"""

import math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from workbench import (
    GOLD,
    BLUE,
    CYAN,
    SHADE,
    INK,
    WHITE,
    RED,
    SIZE,
    LZ,
    ITALIC,
    art,
    back,
    centre,
    duck_icon,
    emboss,
    fit,
    frame,
    label,
    layer,
    place,
    scale,
    shine,
    streaks,
    tag,
    tilt,
    typeface,
    window,
    wordmark,
)
from timeline import OUT, rows

COVERS = ["A-Roadworthy", "B-Emergency-Duck", "C-Tractor-Factor"]


def headline(s, px, w, hot=False):
    base = typeface(s, px, WHITE, ITALIC, round(px * 0.050), round(px * 0.090), edge=(4, 4, 24))
    # Keep the actual italic outline as our mask. Only white faces acquire
    # an ink gradient. The heavy shadow survives a thumbnail at 160 pixels.
    rgb = np.array(base)
    a = (rgb[:, :, 0].astype("f") / 255)[:, :, None]
    hi, lo = ((255, 248, 165), (255, 161, 0)) if hot else ((255, 255, 255), (218, 242, 255))
    ramp = np.linspace(hi, lo, base.height)[:, None, :]
    rgb[:, :, :3] = np.where(a > 0.48, np.rint(a * ramp), rgb[:, :, :3]).astype("u1")
    return fit(Image.fromarray(rgb), w, px * 1.3, LZ, False)


def paired(title1, title2, px1, px2, w, gap=-10, angle=4):
    a = headline(title1, px1, w)
    b = headline(title2, px2, w, True)
    im = layer(max(a.width, b.width), a.height + b.height + gap)
    centre(im, a, im.width / 2, a.height / 2)
    centre(im, b, im.width / 2, a.height + gap + b.height / 2)
    return tilt(im, angle)


def burst(w, h, cx, cy, hot=False):
    # Screen-printed wedge with ordered dots. The title remains clean.
    y, x = np.ogrid[:h, :w]
    ax = (x - cx).astype("f")
    ay = (y - cy).astype("f")
    d = np.clip(np.hypot(ax, ay) / (0.80 * max(w, h)), 0, 1)
    angle = np.arctan2(ay, ax)
    v = (np.cos(angle * 26 + 0.61) > 0) * 0.145 + (np.cos(angle * 13 - 0.12) > 0.97) * 0.12
    shade = np.clip(1.15 - 1.4 * d + v, 0, 1)
    mask = ((x % 17 - 8) ** 2 + (y % 17 - 8) ** 2) < (5.8 * np.clip(d * 2.2, 0.23, 1)) ** 2
    shade *= np.where(mask, 0.78, 1)
    a, b = ((209, 37, 10), (255, 230, 90)) if hot else ((5, 13, 62), (32, 114, 246))
    return Image.fromarray(np.stack([(u + (v - u) * shade).astype("u1") for u, v in zip(a, b)], axis=2))


def keyline(im, r=13):
    # Outline around source ink, including the existing dark sprite edges.
    w, h = im.size
    base = layer(w + 4 * r, h + 4 * r)
    tmp = layer(*base.size)
    place(tmp, im, 2 * r, 2 * r)
    a = tmp.getchannel("A")
    for radius, tint in [(r + 6, SHADE), (r, WHITE), (4, INK)]:
        blur = a.filter(ImageFilter.GaussianBlur(radius * 0.72))
        p = blur.point(lambda x: min(255, max(0, (x - 33) * 6)))
        stroke = layer(*base.size, tint)
        stroke.putalpha(p)
        place(base, stroke, 0, 0)
    place(base, tmp, 0, 0)
    return emboss(base, round(r * 0.75))


def exclaim(c, x, y, k=1, flip=False):
    d = ImageDraw.Draw(c)
    for j, a in enumerate((-52, -22, 10)):

        def at(r, b):
            return (
                round(x + (-1 if flip else 1) * r * k * math.cos(math.radians(b))),
                round(y + r * k * math.sin(math.radians(b))),
            )

        length = [124, 160, 104][j]
        p = [at(20, a), at(length, a - 7), at(length, a + 7)]
        d.polygon(p, fill=[CYAN, GOLD, WHITE][j], outline=SHADE, width=5)


def badge(c, x, y, w, ver=False, angle=0):
    mark = emboss(wordmark(w), max(6, w // 80))
    centre(c, tilt(mark, angle) if angle else mark, x, y)
    if ver:
        q = tag("0.8", 66, CYAN, INK, False)
        centre(c, tilt(q, angle) if angle else q, x + w / 2 + 116, y - 31)


def menu_label(c, x, y, s, px, col, w=1000):
    q = tag(s, px, col, WHITE, False)
    centre(c, fit(q, w, px * 1.5, LZ, False), x, y)


def a(size):
    w, h = size
    v = w < h
    im = frame("bare", 2255)
    sx = rows("bare")[2255]["sx"]
    if not v:
        c = window(im, w, h, sx - 30, 105, 178, (0, 54, 400, 200))
        centre(c, tilt(label(99), 5), 368, 300)
        # A countdown-free variant of the calendar's footage-first cover.
        for s, px, col, fg, x, y in [
            ("ADVENT BONUS", 56, RED, WHITE, 84, 662),
            ("TRACTOR FACTOR", 73, BLUE, WHITE, 82, 737),
            ("ROADWORTHY?", 142, GOLD, INK, 62, 833),
        ]:
            place(c, tag(s, px, col, fg, False), x, y)
        badge(c, 1522, 892, 575)
    else:
        c = back(size, 0)
        pane = window(im, w, h - 338, sx, 119, 104, (0, 54, 400, 220))
        place(c, pane, 0, 338)
        d = ImageDraw.Draw(c)
        d.rectangle((0, 328, w, 337), GOLD)
        badge(c, 505, 214, 590)
        menu_label(c, 514, 1184, "ADVENT BONUS", 74, RED)
        menu_label(c, 514, 1296, "TRACTOR FACTOR", 100, BLUE)
        centre(c, tag("ROADWORTHY?", 132, GOLD, INK, False), 514, 1442)
    return c


def b(size):
    w, h = size
    v = w < h
    if v:
        c = burst(w, h, 549, 1047)
        streaks(c, 35, 55)
        badge(c, 451, 244, 513, False, 4)
        centre(c, paired("EMERGENCY", "DUCK!", 195, 267, 865, -24), 507, 525)
        duck = keyline(scale(duck_icon(), 46), 15)
        centre(c, tilt(duck, -8), 453, 927)
        exclaim(c, 740, 913, 0.91)
        tractor = scale(art("turntable/t3-48", True), 6)
        centre(c, keyline(tractor, 8), 500, 1332)
        menu_label(c, 500, 1565, "TRACTOR FACTOR", 81, RED)
        shine(c, 918, 552, 34)
    else:
        c = burst(w, h, 1350, 520)
        streaks(c, 35, 55)
        badge(c, 492, 196, 543, False, 4)
        centre(c, paired("EMERGENCY", "DUCK!", 235, 320, 970, -26), 534, 543)
        menu_label(c, 439, 910, "TRACTOR FACTOR", 83, RED)
        duck = keyline(scale(duck_icon(), 50), 14)
        centre(c, tilt(duck, -6), 1312, 263)
        exclaim(c, 1633, 250, 1.15)
        tractor = keyline(scale(art("turntable/t3-48", True), 9), 11)
        centre(c, tractor, 1491, 768)
        shine(c, 136, 408, 32)
        shine(c, 997, 704, 36)
    return c


def c(size):
    w, h = size
    v = w < h
    im = burst(w, h, 465 if v else 523, 476 if v else 566)
    amber = burst(w, h, 516 if v else 1440, 1227 if v else 505, True)
    mask = Image.new("L", size)
    d = ImageDraw.Draw(mask)
    start, end = ((0, 986), (w, 715)) if v else ((1126, 0), (763, h))
    d.polygon([start, end, (w, h), (0, h) if v else (w, 0)], 255)
    im.paste(amber, (0, 0), mask)
    dr = ImageDraw.Draw(im)
    for u, tint in [(77, SHADE), (51, GOLD), (19, WHITE)]:
        dr.line((start, end), tint, u)
    streaks(im, 12, 61)
    if v:
        badge(im, 400, 251, 540, True, 5)
        centre(im, paired("TRACTOR", "FACTOR", 256, 260, 844, -18), 497, 580)
        preview = keyline(scale(art("turntable/t6-0", True), 11), 13)
        centre(im, preview, 529, 1171)
        shine(im, 185, 996, 34)
    else:
        badge(im, 397, 207, 549, True, 4)
        centre(im, paired("TRACTOR", "FACTOR", 266, 280, 891, -23), 487, 607)
        preview = keyline(scale(art("turntable/t6-0", True), 11), 13)
        centre(im, preview, 1391, 543)
        shine(im, 875, 277, 37)
        shine(im, 1787, 474, 42)
    return im


def render(folder=OUT / "thumbnails"):
    folder.mkdir(parents=True, exist_ok=True)
    for j, fn in enumerate([a, b, c]):
        for fmt, size in SIZE.items():
            im = fn(size)
            assert im.size == size
            path = folder / (COVERS[j] + "-" + fmt + ".png")
            im.save(path, compress_level=7)
            assert path.stat().st_size < 2_000_000 and Image.open(path).size == size
            print(path.name, path.stat().st_size, flush=True)


if __name__ == "__main__":
    render()
