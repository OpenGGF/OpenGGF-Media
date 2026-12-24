"""Project the field marker below the moving foreground of the original take.

In this shot the ocean and clouds keep a full blue channel, while every
asteroid colour has zero blue. Only key the lower ocean. The label and
controller sit outside the gameplay frame and never mask the driver.
"""

import math
from PIL import ImageDraw
from workbench import GOLD, WHITE, SHADE, INK, centre, lerp, out, smooth, spring, tag, unit, window


def camera(v, t):
    a = smooth((t - 16) / 160)
    if v:
        return 0, 333, 1080, 1110, 175 + 8 * a, 116, 163 - 16 * a
    return 160, 79, 1600, 896, 171 + 8 * a, 112, 268 - 54 * a


def lens(v, t, src):
    x, y, w, h, cx, cy, n = camera(v, t)
    return window(src, w, h, cx, cy, n, (0, 53, 320, 224))


def locator(c, t, v, src, pane):
    if t < 5:
        return
    left, top, w, h, *_ = camera(v, t)
    x = round((420 if v else 722) - (1.11 if v else 1.27) * t)
    y = round((1080 if v else 740) + 11 * math.sin(t * 0.079))
    endx = 508 if v else 955
    endy = 1532 if v else 1030
    # Make the pointer touch the ocean first and draw the leader to its caption.
    p = out((t - 5) / 12)
    d = ImageDraw.Draw(c)
    pos = (round(lerp(x, endx, p)), round(lerp(y, endy, p)))
    for width, col in ((18, SHADE), (8, WHITE)):
        d.line((x, y, *pos), col, width)
    r = round(27 + 17 * (1 - p) + 4 * math.sin(t * 0.225))
    for rad, col in [(r + 6, SHADE), (r, WHITE), (r - 6, GOLD), (r - 15, INK)]:
        d.ellipse((x - rad, y - rad, x + rad, y + rad), fill=col)
    # Preserve the original foreground at its original time and scale.
    mask = src.getchannel("B").point(lambda v: 255 if v == 0 else 0)
    ImageDraw.Draw(mask).rectangle((0, 0, 319, 122), fill=0)
    near = lens(v, t, mask)
    c.paste(pane, (left, top), near)
    label = tag("THE FIELD", 61 if v else 63)
    centre(c, label, endx + round(347 * (1 - spring((t - 10) / 12))), endy, unit((t - 10) / 7))
