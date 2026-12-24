"""The two Roadworthy? bonus layouts. See timeline.py for the direction and source clocks."""

import math
from functools import lru_cache

import numpy as np
import field
from PIL import Image, ImageDraw

from slates import closing, intro, parts, rail, tab_motion
from timeline import BY_KEY, FADE, INSPECTION, SHOTS, SPIKES, TOTAL, TOUR, rows, shot
from workbench import (
    GOLD,
    INK,
    LZ,
    NN,
    PAPER,
    SHADE,
    SIZE,
    UPRIGHT,
    WHITE,
    art,
    back,
    bands,
    bezel,
    centre,
    cold,
    duck_icon,
    fit,
    flare,
    frame,
    label,
    layer,
    lerp,
    out,
    place,
    scale,
    shine,
    smooth,
    streaks,
    tag,
    text,
    tilt,
    unit,
    window,
)


@lru_cache(60)
def pad(keys, w):
    """MD-style key monitor. RIGHT DOWN LEFT UP JUMP ACCEPT in capture order."""
    im = layer(660, 357)
    d = ImageDraw.Draw(im)
    body = (15, 32, 80)
    rim = (118, 152, 220)
    d.ellipse((14, 9, 646, 303), body, outline=rim, width=9)
    for x in [145, 515]:
        d.ellipse((x - 137, 80, x + 137, 345), body, outline=rim, width=9)
        d.ellipse((x - 119, 59, x + 119, 289), body)
    d.rounded_rectangle((170, 66, 490, 268), 75, body)
    d.rounded_rectangle((252, 214, 422, 335), 41, body)
    # A shallow arch for the grips.
    mask = im.getchannel("A")
    md = ImageDraw.Draw(mask)
    md.ellipse((170, 249, 490, 407), fill=0)
    im.putalpha(mask)
    d.arc((170, 249, 490, 407), 207, 333, fill=rim, width=8)
    d.ellipse((63, 72, 257, 266), fill=(7, 20, 64), outline=(60, 102, 185), width=5)
    for i, (x, y) in enumerate(((216, 169), (160, 225), (104, 169), (160, 113))):
        fill = GOLD if keys & (1 << i) else (84, 115, 177)
        d.rounded_rectangle((x - 25, y - 25, x + 25, y + 25), 5, fill=fill)
    d.rectangle((135, 144, 185, 194), fill=(84, 115, 177))
    d.rounded_rectangle((299, 133, 363, 159), 12, fill=GOLD if keys & 32 else rim)
    for j, k in enumerate("ABC"):
        x = 439 + j * 67
        y = 208 - j * 27
        on = j == 0 and bool(keys & 16)
        d.ellipse((x - 31, y - 31, x + 31, y + 31), fill=GOLD if on else (72, 105, 170))
        centre(im, text(k, 45, INK if on else PAPER, 55, UPRIGHT, True), x, y - 2)
    return scale(im, w / 660, LZ)


def input_rail(c, rec, t, y=42, v=False, padx=0, small=False):
    w = c.width
    controller = pad(rec["input"], 148 if v else 128)
    marker = tag("SCRIPTED INPUT", 30 if v else 27, INK, PAPER, False, 0.75)
    x = padx + (80 if v else 0)
    centre(c, controller, x + controller.width / 2, y)
    place(c, marker, w - padx - marker.width - (112 if v else 0), y - marker.height / 2)


@lru_cache(30)
def heading(line, vertical):
    if vertical:
        return text(line, 115, WHITE, 885)
    return text(line, 70, WHITE, 1328)


def title(c, line, t, n, v, y=None, delay=3, px=112):
    if not line:
        return
    if y is None:
        y = 316 if v else 1029
    im = heading(line, v) if px == 112 else text(line, px, WHITE, 878 if v else 1280)
    x = (514 if v else 957) + tab_motion(t, delay) * (-1140) + 1140 * smooth((t - n + 8) / 8)
    centre(c, im, x, y, unit((t - delay) / 6))


def border(c, im, x, y):
    bezel(c, im, x, y, 8 if c.width > c.height else 6)


def phone_raw(c, src, y=431):
    # Use all 400:224 (25:14) pixels. The 320px sources take the other lens.
    assert src.width == 400
    pane = src.resize((2100, 1176), NN).resize((1050, 588), Image.Resampling.BOX)
    border(c, pane, 15, y)


def close(c, src, x, y, visible=150, bounds=(0, 54, 400, 201), ht=405, top=1185):
    # Detail window below the complete native image. Never slice an HUD line.
    pane = window(src, 900, ht, x, y, visible, bounds)
    border(c, pane, 73, top)
    brackets(c, top, ht, GOLD)


def brackets(c, top, ht, colour):
    d = ImageDraw.Draw(c)
    for cx in [73, 973]:
        for cy in [top, top + ht]:
            d.line((cx, cy, cx + (26 if cx == 73 else -26), cy), colour, 6)
            d.line((cx, cy, cx, cy + (25 if cy == top else -25)), colour, 6)


@lru_cache(32)
def good(w):
    r = layer(370, 342)
    d = ImageDraw.Draw(r)
    d.ellipse((33, 36, 342, 334), fill=(16, 152, 106), outline=SHADE, width=11)
    d.ellipse((52, 54, 321, 312), outline=WHITE, width=6)
    for off, col, wd in [(7, SHADE, 50), (0, WHITE, 38)]:
        d.line(
            [(96 + off, 163 + off), (168 + off, 238 + off), (316 + off, 41 + off)],
            col,
            wd,
            joint="curve",
        )
    return fit(r, w, w)


def way_up(c, s, t, src, r, v):
    # Actual wheel angle. The marker stays in the clear even at the apex.
    cx, cy = r["sx"], max(106, r["sy"] + 6)
    if v:
        im = window(src, 1080, 864, cx, cy, 135, (0, 54, 400, 200))
        border(c, im, 0, 643)
        dx, dy = 520, 363
        input_rail(c, r, t, 1560, True)
        scale_pct = 76
    else:
        im = window(src, 1600, 896, cx - 23, cy, 200, (0, 54, 400, 200))
        border(c, im, 160, 79)
        dx, dy = 493, 506
        input_rail(c, r, t, 39, False, 160)
        scale_pct = 83
    if t < 190:
        item = tilt(label(scale_pct), -r["angle"] * 360 / 256)
        u = 1 - tab_motion(t, -3, 13)
        leave = smooth((t - 178) / 12)
        x = dx - 990 * (1 - u) - 886 * leave
        centre(c, item, x, dy)
    elif t >= 190:
        u = t - 190
        q = good(300 if v else 308)
        if u < 9:
            q = scale(q, 1 + 0.85 * (1 - unit(u / 9)) ** 3, LZ)
        centre(c, q, dx, dy, unit((u + 1) / 3))
        for angle in (-54, 45, 147, 204):
            a = math.radians(angle)
            reach = 128 + 83 * out(u / 16)
            shine(
                c,
                dx + round(reach * math.cos(a)),
                dy + round(reach * math.sin(a)),
                round(25 * (1 - unit(u / 22))),
            )
    if not v:
        # A moving inspection stripe replaces a second line of copy.
        rail(c, 445, 1013, 1030, t)


def service(c, s, t, i, src, r, v):
    cx, cy = r["sx"], r["sy"]
    lead = unit((i - 613) / 17) * (1 - unit((i - 690) / 15))
    if v:
        title(c, s.line, t, s.length, True, y=293)
        phone_raw(c, src, 408)
        input_rail(c, r, t, 1073, True)
        # The loop pushes the cab near the HUD. Track inside the gap
        # between the two HUD blocks as it climbs.
        if i >= 696:
            close(c, src, 222, cy - 3, 138, bounds=(154, 0, 304, 201), ht=450, top=1130)
        else:
            close(c, src, cx + 14 + 10 * lead, cy - 6 - 17 * lead, 180, ht=450, top=1130)
    else:
        # The first five pickups have an uninterrupted HUD. Cut in on the
        # mechanic, keep the spanner and approval in, then let the loop finish.
        if 634 <= i < 702:
            im = window(src, 1600, 896, cx + 22, cy - 23, 200, (0, 54, 400, 201))
        else:
            im = src.resize((1600, 896), NN)
        border(c, im, 160, 79)
        input_rail(c, r, t, 39, False, 160)
        title(c, s.line, t, s.length, False)
    if 652 <= i < 680:
        # The editorial glint lands on the plate, outside the real action.
        a = i - 652
        for x, y in [(117, 288), (909, 249)] if v else [(616, 1000), (1292, 1005)]:
            shine(c, x, y, round(23 * max(0, 1 - abs(a - 8) / 10)))


def dazzle(c, x, y, t, scale_factor=1):
    if not 0 <= t < 31:
        return
    d = ImageDraw.Draw(c)
    for n, a in enumerate((-32, 0, 32)):
        u = unit((t - 2 * n) / 18)
        if u <= 0 or u >= 1:
            continue
        angle = math.radians(a)
        p = (16 + 90 * u) * scale_factor
        q = p + (1 - u) * 99 * scale_factor
        d.line(
            (
                x + p * math.cos(angle),
                y + p * math.sin(angle),
                x + q * math.cos(angle),
                y + q * math.sin(angle),
            ),
            WHITE if n == 1 else GOLD,
            round(12 * scale_factor),
        )


def horn(c, s, t, i, src, r, v):
    # The choice really waits on the player. No repeated drive frame.
    if v:
        title(c, s.line, t, s.length, True, 293)
        phone_raw(c, src, 408)
        input_rail(c, r, t, 1073, True)
    else:
        border(c, src.resize((1600, 896), NN), 160, 79)
        input_rail(c, r, t, 39, False, 160)
        title(c, s.line, t, s.length, False)
    # Punch up the actual parts screen, never fake a second menu option.
    if v:
        x, y = 490, 1360
        if i < 1788:
            for j in (0, 1):
                px = x - 200 + 430 * j
                im = scale(art("part-4", True) if j == 0 else duck_icon(), 17)
                centre(c, im, px, y + round(13 * math.sin(0.09 * t + j)), 1 if j == 0 else 0.73)
            centre(c, text("?", 128, GOLD), x, y)
        else:
            a = i - 1788
            k = 27 if i < 1949 else 27 + round(4 * max(0, 1 - (i - 1949) / 12))
            duck = duck_icon()
            centre(c, scale(duck, k), x + 180 * tab_motion(a, 0), y + round(16 * math.sin(a * 0.14)))
            dazzle(c, x + duck.width * k // 2, y - 32, i - 1949, 1.2)
    elif 1788 <= i < 1914:
        a = i - 1788
        x, y = 1260, 646
        k = 17
        x += round(600 * tab_motion(a, -1, 13) + 720 * smooth((i - 1903) / 11))
        y += round(14 * math.sin(a * 0.124))
        centre(c, scale(duck_icon(), k), x, y)
        if a < 48:
            shine(c, x + 105, y - 76, round(34 * max(0, 1 - abs(a - 21) / 12)))
    elif 1949 <= i < 1980:
        dazzle(c, 1120, 599, i - 1949)


def full_driver(c, s, t, i, src, r, v):
    # The uncut whole driving field in 16:9. In portrait use a native frame
    # plus the same-clock inset or a text-free shot completely below the HUD.
    name = s.key
    if name == "retest":
        if v:
            title(c, s.line, t, s.length, True, 298)
            phone_raw(c, src, 425)
            input_rail(c, r, t, 1082, True)
            close(c, src, 221, r["sy"] - 5, 134, bounds=(154, 0, 304, 201))
        else:
            border(c, src.resize((1600, 896), NN), 160, 79)
            input_rail(c, r, t, 39, False, 160)
            title(c, s.line, t, s.length, False)
        return
    if name == "inspect":
        # All native text survives. The lower window in portrait isolates the
        # flying wheels and inspector without taking any letters from the text.
        if v:
            title(c, "SECOND OPINION", t, s.length, True, 292)
            phone_raw(c, src, 408)
            close(c, src, 205, 114, 180, bounds=(0, 80, 400, 147), ht=325, top=1138)
        else:
            border(c, src.resize((1600, 896), NN), 160, 79)
            title(c, "SECOND OPINION", t, s.length, False)
        return
    assert name == "finish"
    x = 9568 - r["camx"]
    if v:
        title(c, s.line, t, s.length, True, 289)
        phone_raw(c, src, 405)
        input_rail(c, r, t, 1063, True)
        if i >= 2640:
            # Once it locks, let the original "SONIC HAS PASSED" answer
            # the question. All of ACT 1, no edges of the counting bonuses.
            detail = src.crop((129, 44, 279, 100)).resize((900, 336), NN)
            border(c, detail, 73, 1175)
            brackets(c, 1175, 336, GOLD)
        else:
            # Follow the driver over the ledge, then let the post take over.
            top = 145 if i >= 2631 else 56
            pull = smooth((i - 2405) / 20)
            focus_y = lerp(r["sy"] - 3, 171, pull)
            close(
                c,
                src,
                min(x, r["sx"] + 11),
                focus_y,
                150 - 50 * pull,
                bounds=(0, top, 400, 201),
                ht=468,
                top=1120,
            )
    else:
        if 2421 <= i < 2631:
            # Cut in on the real tractor face; time the pull-in to the spin.
            im = window(src, 1600, 896, x, 163, 200 - 100 * smooth((i - 2425) / 55), (0, 63, 400, 221))
        else:
            im = src.resize((1600, 896), NN)
        border(c, im, 160, 79)
        input_rail(c, r, t, 39, False, 160)
        title(c, s.line, t, s.length, False)


def spikes(c, s, t, v):
    # No controller overlay across two independent inputs. The lower (or
    # right) run is offset by 62 frames, so there is time to see each hit.
    # The count is the number of objects the game says it destroyed.
    w, h = c.size
    c.paste(flare(w, h, w // 2, round(h * 0.53)))
    streaks(c, t, 58)
    start = tab_motion(t, 2, 13)
    x = (517 if v else 960) - round(1400 * start)
    centre(c, text("SPIKE TEST", 114 if v else 109, WHITE, 829), x, 240 if v else 78)
    if not v:
        centre(c, tag("SCRIPTED INPUTS", 29, INK, PAPER, False), 1650, 73)
    for j, (name, a) in enumerate(SPIKES):
        i = a + t
        r = rows(name)[i]
        src = frame(name, i)
        cx, cy = r["sx"] + 16, r["sy"] + 3
        if v:
            x0, y0 = 25, 408 + 645 * j
            sw, sh = 752, 526
            title_y = y0 - 67
            lblx = 405
            scorex = 890
            capx = 890
        else:
            x0, y0 = 55 + j * 930, 233
            sw, sh = 880, 616
            title_y = y0 - 64
            lblx = x0 + sw // 2
            scorex = x0 + 670
            capx = x0 + 384
        # Keep clear of the score and boost meter on the wide lens. One
        # short, HUD-free close-up per run follows the actual impact. Come
        # back out when the first driver flies into the spilled rings.
        if (741 <= i <= 803 and not j) or (742 <= i <= 833 and j):
            panel = window(src, sw, sh, cx, cy, 188 if v else 176, (0, 54, 320, 218))
        else:
            panel = src.resize((sw * 2, sh * 2), NN).resize((sw, sh), Image.Resampling.BOX)
        border(c, panel, x0, y0)
        plate_title = "HOLD X TO BOOST" if j else "COAST"
        firing = r["firing"] > 0
        lab = tag(plate_title, 53 if v else 56, GOLD if j else PAPER)
        tick = tab_motion(t, 3 * j, 14)
        centre(c, lab, lblx + round(1040 * tick), title_y)
        if firing:
            shine(c, lblx - lab.width // 2 - 20, title_y, 24 + round(5 * math.sin(t * 0.36)))
            shine(c, lblx + lab.width // 2 + 15, title_y, 15 + round(4 * math.sin(t * 0.36)))
        n = r["hits"]
        near = t - (806 - a)
        num = text(str(n), 171 if v else 132, GOLD if n else WHITE)
        if n and -11 <= near <= 21:
            num = scale(num, 1 + 0.41 * max(0, 1 - (near % (11 if near < 0 else 22)) / 16) ** 2, LZ)
        y = y0 + 289 if v else 942
        centre(c, num, scorex, y)
        if v:
            for p, word in enumerate(["SPIKES", "BROKEN"]):
                centre(c, text(word, 48, PAPER, 168), capx, y - 167 + 48 * p)
        else:
            centre(c, text("SPIKES BROKEN", 68, PAPER, 469), capx, y + 1)
    if v:
        centre(c, tag("SCRIPTED INPUTS", 28, INK, PAPER, False), 891, 1516)


@lru_cache(12)
def follow(name, i, count):
    # Smooth only the editorial camera on the four-game grid. Footage and
    # controls always advance on their original 60 Hz clocks.
    y = np.array([r["sy"] % 2048 for r in rows(name)[i : i + count]], dtype=float)
    kernel = np.hanning(13)
    return np.convolve(np.pad(y, 6, mode="edge"), kernel / kernel.sum(), "valid")


def tour(c, s, t, v):
    # Each entire pane is below the native HUD. There are no sliced words.
    c.paste(back(c.size, t))
    start = tab_motion(t, 2, 14)
    line = tag("4 GAMES", 70 if v else 85)
    x = round((260 if v else 596) - 1100 * start)
    y = 234 if v else 92
    centre(c, line, x, y)
    centre(c, text("87 STOPS", 97 if v else 116, GOLD), x + (431 if v else 560), y)
    for j, (word, name, a) in enumerate(TOUR):
        i = a + t
        im = frame(name, i)
        r = rows(name)[i]
        sy = follow(name, a, s.length + 14)[t]
        if v:
            ww, hh = 1050, 291
            x, y = 15, 344 + j * 312
            lens = 224
        else:
            ww, hh = 900, 387
            x, y = 45 + (j % 2) * 929, 204 + (j // 2) * 419
            lens = 180
        # The CD car enters from the left edge. Leave the label on the right
        # of that panel and the other three on the left.
        cx = r["sx"] + (19 if j == 3 else -18)
        pane = window(
            im, ww, hh, cx, sy - 3, lens, (0, 54 if j in (1, 2, 3) else 56, 400, 193 if j == 3 else 200)
        )
        border(c, pane, x, y)
        nameplate = tag("SONIC 3&K" if v and j == 2 else word, 44 if v else 39)
        dx = round((1 - out((t - j * 2) / 12)) * 500)
        xx = x + ww - 88 + dx - nameplate.width if j == 3 else x + 20 - dx
        place(c, nameplate, xx, y + 13)
    centre(c, text("SCRIPTED INPUTS", 28 if v else 26, PAPER, 413), 516 if v else 960, 316 if v else 158)


def flight(c, s, t, i, src, r, v):
    name = s.key
    instart = BY_KEY["snow"].start
    total = BY_KEY["space"].start - instart
    u = t + s.start - instart
    if name == "snow":
        # The level wraps vertically. Compose in displayed coordinates.
        if v:
            title(c, s.line, u, total, True, 295)
            phone_raw(c, src, 416)
            input_rail(c, r, t, 1076, True)
            close(c, src, r["sx"], r["sy"] % 2048, 180, ht=430, top=1153)
        else:
            border(c, src.resize((1600, 896), NN), 160, 79)
            input_rail(c, r, t, 39, False, 160)
            title(c, s.line, u, total, False)
        return
    if name == "wing":
        a = smooth((t - 19) / 57)
        if v:
            im = window(
                src, 1080, 865, lerp(179, 162, a), lerp(112, 141, a), lerp(84, 199, a), (0, 55, 320, 224)
            )
            border(c, im, 0, 463)
            title(c, s.line, u, total, True, 295)
            input_rail(c, r, t, 1410, True)
        else:
            im = window(
                src,
                1600,
                896,
                lerp(179, 161, a),
                lerp(118, 141, a),
                lerp(100, 286, a),
                (0, 55, 320, 224),
            )
            border(c, im, 160, 79)
            title(c, s.line, u, total, False)
            input_rail(c, r, t, 39, False, 160)
        return
    assert name == "space"
    x, y, *_ = field.camera(v, t)
    im = field.lens(v, t, src)
    border(c, im, x, y)
    input_rail(c, r, t, 1532 if v else 39, v, 0 if v else 160)
    field.locator(c, t, v, src, im)


def paint(s, f, size):
    t = f - s.start
    if s.key == "intro":
        return intro(t, size)
    if s.key == "parts":
        return parts(t, size)
    if s.key == "exit":
        return closing(t, size)
    c = back(size, f)
    v = size[0] < size[1]
    if s.key in ("tour", "spikes"):
        (spikes if s.key == "spikes" else tour)(c, s, t, v)
        return c
    i = s.source(f)
    src = frame(s.take, i)
    r = rows(s.take)[i]
    if s.key == "loop":
        way_up(c, s, t, src, r, v)
    else:
        fn = {"service": service, "horn": horn, "space": flight, "snow": flight, "wing": flight}.get(
            s.key, full_driver
        )
        fn(c, s, t, i, src, r, v)
    return c


def master_fade(c, f):
    """The absolute last pass. No stickers, player, pad or mascot after this.

    At the cut into the inspection, the engine already applies a matching
    21-step fade-in to the entire game image. Use the source contribution
    once. Grade the other elements, including the registration brackets
    on the inset. Check the whole frame in the encoder for every transition.
    """
    if f >= TOTAL - FADE:
        return cold(c, f - (TOTAL - FADE), FADE)
    if INSPECTION - FADE + 1 <= f < INSPECTION:
        return cold(c, f - (INSPECTION - FADE + 1), FADE)
    if INSPECTION <= f < INSPECTION + FADE - 1:
        n = f - INSPECTION
        if n == 0:
            return Image.new("RGB", c.size)
        a = cold(c, FADE - 1 - n, FADE)
        if c.width > c.height:
            rect = (160, 79, 1760, 975)
            a.paste(c.crop(rect), rect)
        else:
            mask = Image.new("L", c.size, 0)
            d = ImageDraw.Draw(mask)
            d.rectangle((15, 408, 1064, 995), 255)
            d.rectangle((73, 1138, 972, 1462), 255)
            brackets(mask, 1138, 325, 0)
            a.paste(c, (0, 0), mask)
        return a
    return c


def picture(f, fmt):
    s = shot(f)
    size = SIZE[fmt]
    c = paint(s, f, size)
    if s.cut != "cut" and f - s.start < 14:
        old = SHOTS[SHOTS.index(s) - 1]
        c = bands(paint(old, f, size), c, f - s.start, 14, s.cut == "peel")
    return master_fade(c, f)
