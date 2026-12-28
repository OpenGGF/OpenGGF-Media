"""YouTube thumbnails in the house style: thumbnail.py BG_16x9.png BG_9x16.png OUT_DIR DOOR LINE1 LINE2

BG_* are frames grabbed from the day's own render. Writes OUT_DIR/thumb-16x9.png (1280x720) and
OUT_DIR/thumb-9x16.png (1080x1920, for a Short)."""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

from house_style import BLUE, INK, LEAN, RED, WHITE, YELLOW, DISPLAY_I, T, paste, slab, wordmark


def canvas(path, w, h):
    im = Image.open(path).convert("RGB").resize((w, h), Image.LANCZOS)
    return np.asarray(im, np.float32).copy()


def fit(text, size, colour, max_w, *a, **k):
    """T() at `size`, smaller if needed so the line is at most max_w wide."""
    t = T(text, size, colour, *a, **k)
    while t.shape[1] > max_w and size > 20:
        size = int(size * 0.94)
        t = T(text, size, colour, *a, **k)
    return t


def plate(c, label, size, colour, ink, x, y):
    t = T(label, size, ink, DISPLAY_I, stroke=0, shadow=0)
    p = slab(t.shape[1] + 60, t.shape[0] + 8, colour)
    paste(c, p, x, y, 1)
    paste(c, t, x + 38, y + 4, 1)
    return p.shape


def landscape(bg, door, l1, l2):
    W, H = 1920, 1080
    c = canvas(bg, W, H)
    ys, xs = np.mgrid[0:H, 0:W]
    band = (ys > 600) & (xs - LEAN * (H - ys) < 1260)          # lower-left band, leaning like the cards
    c[band] = c[band] * 0.12 + np.array(BLUE, np.float32) * 0.88
    edge = (ys > 588) & (ys <= 600) & (xs - LEAN * (H - ys) < 1260)
    c[edge] = np.array(YELLOW, np.float32)
    wm = wordmark(150)
    paste(c, wm, 50, 36, 1)
    plate(c, door, 64, RED, WHITE, 120, 560)
    a = T(l1, 120, WHITE)
    b = T(l2, 220, YELLOW)
    paste(c, a, 110, 650, 1)
    paste(c, b, 40, 770, 1)
    return Image.fromarray(np.clip(c, 0, 255).astype(np.uint8)).resize((1280, 720), Image.LANCZOS)


def landscape_light(bg, door, l2):
    """Footage first: the logo and two plates at the edges, nothing across the games."""
    W, H = 1920, 1080
    c = canvas(bg, W, H)
    wm = wordmark(130)
    t = T(l2, 120, INK, DISPLAY_I, stroke=0, shadow=0)
    y = H - 60 - t.shape[0] - 8
    p = slab(t.shape[1] + 80, t.shape[0] + 8, YELLOW)
    # bottom right, centred on the YOUR WAY plate's row
    paste(c, wm, W - 44 - wm.shape[1], y + p.shape[0] / 2 - wm.shape[0] / 2, 1)
    paste(c, p, 40, y, 1)
    paste(c, t, 40 + 50, y + 4, 1)
    plate(c, door, 64, RED, WHITE, 40 + LEAN * 90, y - 96)
    return Image.fromarray(np.clip(c, 0, 255).astype(np.uint8)).resize((1280, 720), Image.LANCZOS)


def portrait(bg, door, l1, l2):
    W, H = 1080, 1920
    c = canvas(bg, W, H)
    top = 508
    c[:top] = c[:top] * 0.1 + np.array(BLUE, np.float32) * 0.9
    c[top - 10:top] = np.array(YELLOW, np.float32)
    wm = wordmark(130)
    paste(c, wm, W / 2 - wm.shape[1] / 2, 30, 1)
    t = T(door, 56, WHITE, DISPLAY_I, stroke=0, shadow=0)
    plate(c, door, 56, RED, WHITE, W / 2 - (t.shape[1] + 60) / 2, 182)
    a = fit(l1, 90, WHITE, W - 80)
    b = fit(l2, 150, YELLOW, W - 80)
    paste(c, a, W / 2 - a.shape[1] / 2, 262, 1)
    paste(c, b, W / 2 - b.shape[1] / 2, 340, 1)
    return Image.fromarray(np.clip(c, 0, 255).astype(np.uint8))


if __name__ == "__main__":
    bg16, bg9, out, door, l1, l2 = sys.argv[1:7]
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    landscape(bg16, door, l1, l2).save(out / "thumb-16x9.png", optimize=True)
    portrait(bg9, door, l1, l2).save(out / "thumb-9x16.png", optimize=True)
    landscape_light(bg16, door, l2).save(out / "thumb-16x9-light.png", optimize=True)
    print(out / "thumb-16x9.png", out / "thumb-9x16.png")
