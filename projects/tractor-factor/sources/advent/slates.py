"""House bookends and the parts bench. No game state is modified here."""

import math
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFilter, ImageOps

from timeline import LATCH, STAMP
from workbench import (
    BLUE,
    BODY,
    GOLD,
    INK,
    ITALIC,
    LZ,
    PAPER,
    RED,
    SHADE,
    UPRIGHT,
    WHITE,
    art,
    avatar,
    back,
    centre,
    duck_icon,
    flare,
    frame,
    layer,
    lerp,
    out,
    place,
    plate,
    scale,
    shine,
    spring,
    stamp,
    streaks,
    tag,
    text,
    unit,
    wordmark,
)


def tab_motion(t, delay, span=12):
    return 1 - spring((t - delay) / span, 1.10)


def launch(c, im, x, y, t, delay, from_x=1450):
    if t >= delay:
        centre(c, im, x + from_x * tab_motion(t, delay), y, unit((t - delay) / 5))


def model(c, n, t, cx, baseline, k, rattle=0):
    # Offset the 96px product frame by the centre of its ink. The native
    # preview owns the turning wheels, appliances, exhaust and dust.
    sprite = art(f"turntable/t{n}-{t % 96}")
    x = cx - (42 if n == 0 else 47) * k
    y = baseline - 65 * k + round(rattle)
    d = ImageDraw.Draw(c)
    d.ellipse((cx - 33 * k, baseline - 2 * k, cx + 29 * k, baseline + 4 * k), fill=(2, 8, 42))
    place(c, scale(sprite, k), x, y)


def intro(t, size):
    w, h = size
    v = w < h
    c = back(size, t)
    # Kicker, blue sheet, red drop and gold key line follow the Advent opener.
    # A rolling display model is in the grid's place on an unnumbered bonus.
    cx, cy = (550, 1200) if v else (1570, 504)
    u = unit((t - 4) / 18)
    if u:
        c = Image.blend(c, flare(w, h, cx, cy), 0.92 * u)
    d = ImageDraw.Draw(c)
    edge = lerp(-330, 1042 if v else 1310, out((t + 4) / 12))
    if v:
        y = round(929 - 1000 * (1 - out((t + 4) / 12)))
        d.polygon([(0, 0), (w, 0), (w, y - 96), (0, y + 120)], BLUE)
        d.line((0, y + 120, w, y - 96), GOLD, 11)
    else:
        x1, x2 = round(edge + 0.22 * h / 2), round(edge - 0.22 * h / 2)
        d.polygon([(0, 0), (x1, 0), (x2, h), (0, h)], BLUE)
        d.line((x1, 0, x2, h), GOLD, 11)
    # Thin lighter streaks printed in the deep blue field.
    if v:
        rail, bar, sz = 790, 99, 175
        tabx = 116
    else:
        rail, bar, sz = 792, 93, 194
        tabx = 205
    start = w + 80 - round((w + 80 - (58 if v else 152)) * out((t - 2) / 11))
    band = plate(w, bar, GOLD)
    place(c, band, start, rail)
    kicker = text(
        "OPENGGF 0.8 ADVENT CALENDAR",
        43 if v else 46,
        INK,
        756 if v else 1098,
        family=ITALIC,
        plain=True,
        spacing=4 if v else 6,
    )
    centre(c, kicker, start + (530 if v else 908), rail + bar / 2 + 1)
    bottom = lerp(-104, rail + bar / 2, out((t - 1) / 13))
    half = 56 if v else 54
    if bottom > 0:
        d.rectangle((tabx - half, 0, tabx + half, bottom), (153, 12, 28))
        d.rectangle((tabx - half, 0, tabx + half - 14, bottom), RED)
    centre(c, avatar(sz), tabx, bottom)
    if v:
        launch(c, text("BONUS", 231, WHITE, 717), 573, 345, t, 3)
        launch(c, tag("MOD SHOWCASE", 63, RED, WHITE, False), 564, 504, t, 6)
        launch(c, text("TRACTOR FACTOR", 139, GOLD, 779), 578, 660, t, 9)
    else:
        # A ragged right edge like the calendar's day and title block.
        for im, y, delay in [
            (text("BONUS", 257, WHITE), 320, 3),
            (tag("MOD SHOWCASE", 63, RED, WHITE, False), 497, 6),
            (text("TRACTOR FACTOR", 136, GOLD, 912), 641, 9),
        ]:
            launch(c, im, 367 + im.width / 2, y, t, delay)
    px = 12 if v else 9
    rest = 1544 if v else 751
    # A moving parcel, not a badge pasted over the shot.
    drive = round(-(w - cx + 475) * (1 - spring((t + 4) / 30, 1.045)))
    model(c, 0, t, cx - drive, rest, px, 3 * math.sin(t * 0.22))
    for x, y, s, dly in [
        (cx - 238, rest - 385, 26, 48),
        (cx + 204, rest - 103, 32, 78),
        (cx + 140, rest - 481, 23, 114),
        (cx - 163, rest - 273, 22, 149),
    ]:
        shine(c, x, y, round(s * max(0, 1 - abs(t - dly) / 10)))
    streaks(c, t, 68 if v else 64)
    return c


def rail(c, x, y, w, t):
    d = ImageDraw.Draw(c)
    d.rectangle((x, y, x + w, y + 30), INK)
    d.rectangle((x, y, x + w, y + 6), WHITE)
    for i in range(-1, w // 54 + 2):
        left = x + i * 54 - (3 * t) % 54
        if left < x or left + 42 > x + w:
            continue
        d.polygon([(left, y + 30), (left + 25, y + 30), (left + 42, y + 9), (left + 17, y + 9)], GOLD)


@lru_cache(32)
def dial_digit(n):
    im = layer(105, 131, INK)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((2, 2, 102, 128), 8, fill=(23, 43, 90), outline=(130, 187, 238), width=4)
    centre(im, text(str(n), 133, WHITE, 86, UPRIGHT, True), 51, 63)
    d.line((3, 65, 102, 65), SHADE, 3)
    return im


def dial(c, x, y, value, prev, t):
    for j, factor in enumerate((10, 1)):
        a = (prev // factor) % 10
        z = (value // factor) % 10
        im = dial_digit(z)
        if t < 9 and a != z:
            q = layer(105, 131)
            n = round(out(t / 9) * 131)
            place(q, dial_digit(a), 0, -n)
            place(q, im, 0, 131 - n)
            im = q
        centre(c, im, x + (j - 0.5) * 111, y)


@lru_cache(32)
def tile(n, on, dim):
    im = layer(140, 140)
    d = ImageDraw.Draw(im)
    rim = GOLD if on else (86, 147, 211)
    d.rounded_rectangle((4, 4, 135, 135), 22, fill=(27, 77, 183) if on else INK, outline=rim, width=5)
    part = art("part-" + str(n), True)
    centre(im, scale(part, min(7, 100 // max(part.size))), 70, 70)
    if on:
        d.rounded_rectangle((95, 4, 139, 46), 12, fill=GOLD)
        d.line([(105, 24), (114, 31), (129, 13)], INK, 7, joint="curve")
    if dim:
        im = Image.blend(im, layer(140, 140, (6, 11, 41, 45)), 0.63)
    return im


def parts(t, size):
    w, h = size
    v = w < h
    c = flare(w, h, 547 if v else 1280, 781 if v else 540).copy()
    streaks(c, t, 48)
    fitted = sum(t >= u for u in LATCH)
    elapsed = t - LATCH[fitted - 1] if fitted else 24
    k = 11 if v else 12
    x = 530 if v else 1290
    y = 1101 if v else 960
    cy = 752 if v else 561
    # Index marks and workbench under the real animated garage preview.
    d = ImageDraw.Draw(c)
    radius = 395 if v else 482
    for i in range(88):
        a = math.tau * (i + t * 0.03125) / 88
        r = radius - (23 if i % 4 == 0 else 8)
        d.line(
            (
                x + radius * math.cos(a),
                cy + radius * math.sin(a),
                x + r * math.cos(a),
                cy + r * math.sin(a),
            ),
            fill=(85, 145, 214),
            width=4 if i % 4 == 0 else 2,
        )
    rail(c, x - 441 if v else x - 536, y + 9, 882 if v else 1072, t)
    model(c, fitted, t, x, y, k, -round(16 * math.sin(unit(elapsed / 12) * math.pi)))
    # Two choices per position. Every checked icon matches the real mask (54).
    v0 = 1111 if v else 329
    for j in range(6):
        chosen = (54 >> j) & 1
        for side in (0, 1):
            if v:
                tx, ty = 157 + 147 * j, v0 + 125 + side * 141
            else:
                tx, ty = 128 + 146 * (2 * (j % 2) + side) + 53 * (j % 2), v0 + 181 * (j // 2)
            n = t - LATCH[j]
            on = chosen == side and n >= 0
            im = tile(j * 2 + side, on, n >= 0 and not on)
            if on and n < 8:
                im = scale(im, 1 + 0.13 * (1 - unit(n / 8)) ** 2, LZ)
            delta = (1 - spring((t - j - 1) / 12, 1.2)) * 830
            centre(c, im, tx if v else tx - delta, ty + delta if v else ty)
        if v:
            d.line((tx - 25, v0 + 196, tx + 25, v0 + 196), PAPER, 3)
    u = out((t - 4) / 12)
    mx, my = (262, 260) if v else (192, 135)
    mx -= round(850 * (1 - u))
    dial(c, mx, my, 1 << fitted, 1 << max(0, fitted - 1), elapsed)
    place(c, text("BUILDS" if fitted else "BUILD", 117, GOLD, 462), mx + 123, my - 53)
    q = t - STAMP
    if q >= 0:
        im = stamp("WARRANTY VOID", 86 if v else 83, 7)
        im = scale(im, 1 + 0.84 * (1 - unit(q / 9)) ** 3, LZ) if q < 9 else im
        centre(c, im, 516 if v else 395, 1528 if v else 915, unit((q + 1) / 4))
    return c


# Impact frames are shared with the sound edit. Let one tyre clear the
# inspector, bounce over the bottom rule and return with a passenger.
BOUNCE = (27, 65, 93, 113, 127, 137)


def rolling_tyre(c, t, v):
    if t < 12:
        return
    if t < BOUNCE[0]:
        ht = 156 * (1 - ((t - 12) / 15) ** 2)
    else:
        ht = 0
        for n, (a, z) in enumerate(zip(BOUNCE, BOUNCE[1:])):
            if a <= t < z:
                u = (t - a) / (z - a)
                ht = (143, 79, 43, 19, 8)[n] * 4 * u * (1 - u)
                break
    w = c.width
    # Brake well clear of both link and footer. The duck survives right
    # up to the global palette fade, along with its transport.
    u = unit((t - 12) / 206)
    advance = u * 1.5 if u < 1 / 3 else 1 - 1.125 * (1 - u) ** 2
    x = round(lerp(-148, w * (0.78 if v else 0.84), advance))
    y = round((1362 - ht * 0.4) if v else (913 - ht * 0.80))
    if x < -135 or x > w + 140:
        return
    wheel = scale(art("wheel-" + str((round(54 * advance)) % 8), True), 6 if v else 5)
    d = ImageDraw.Draw(c)
    floor = 1433 if v else 974
    if ht < 113:
        d.ellipse((x - 66, floor - 7, x + 66, floor + 7), SHADE)
    centre(c, wheel, x, y)
    duck = scale(duck_icon(), 7 if v else 6)
    centre(
        c,
        duck,
        x - 4,
        y
        - wheel.height // 2
        - duck.height // 2
        + 7
        + round(4 * math.sin(t * 0.3) - 13 * math.sin(math.pi * unit((t - 219) / 12))),
    )


@lru_cache(2)
def veil(size):
    im = frame("spring", 3668)
    w, h = size
    # The source is only a soft colour wash behind the wordmark.
    im = ImageOps.fit(im, (w // 6, h // 6), Image.Resampling.BILINEAR).filter(
        ImageFilter.GaussianBlur(5)
    )
    return im.resize(size, Image.Resampling.BILINEAR)


def closing(t, size):
    w, h = size
    v = w < h
    c = Image.blend(back(size, t), veil(size), 0.21)
    d = ImageDraw.Draw(c)
    if v:
        d.rectangle((0, 210, w, 1194), BLUE)
        d.line((0, 208, w, 208), GOLD, 10)
        d.line((0, 1197, w, 1197), RED, 12)
        logo = wordmark(819)
        cx, top = 505, 273
        vx, vy = 711, 636
        ry, yy = 877, 1057
    else:
        d.polygon([(460, 0), (1672, 0), (1430, h), (218, h)], BLUE)
        logo = wordmark(856)
        cx, top = 1007, 36
        vx, vy = 1211, 344
        ry, yy = 500, 643
    p = round(440 * (1 - out((t + 4) / 15)))
    centre(c, logo, cx + p, top + logo.height // 2)
    if v:
        launch(c, text("0.8", 255, GOLD, 442), vx, vy, t, 3, 612)
        launch(c, tag("BUNDLED MOD", 96, RED, WHITE, False), 511, ry, t, 6, -992)
        launch(c, tag("openggf.com", 96, GOLD, INK, False), 508, yy, t, 9, -1003)
    else:
        launch(c, text("0.8", 228, GOLD, 456), vx, vy, t, 3, 827)
        launch(c, tag("BUNDLED MOD", 87, RED, WHITE, False), 926, ry, t, 6, -1119)
        launch(c, tag("openggf.com", 87, GOLD, INK, False), 858, yy, t, 9, -1119)
    rolling_tyre(c, t, v)
    if v:
        lines = ("Fan-made and free.", "Not affiliated with SEGA.", "Requires your own ROMs.")
        for i, s in enumerate(lines):
            centre(c, text(s, 39, PAPER, 835, BODY), 508, 1466 + i * 46, unit((t - 11) / 11))
    else:
        centre(
            c,
            text(
                "Fan-made and free. Not affiliated with SEGA. Requires your own ROMs.",
                38,
                PAPER,
                1640,
                BODY,
            ),
            960,
            1011,
            unit((t - 11) / 11),
        )
    return c
