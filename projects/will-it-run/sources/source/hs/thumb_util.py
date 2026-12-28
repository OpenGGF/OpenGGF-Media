"""Shared helpers for the door thumbnail scripts (d13_thumbs.py onwards).

Purpose: cut caption-free backgrounds from capture frames, compose multi-panel backgrounds, label panels with house
plates and write the contact sheet that goes with each packet.
Inputs: capture videos (frame-exact by decode index) or numbered PNG frame folders.
Origin: advent-2026 thumbnail packets for doors 13-24, 4 Dec. Every crop box is checked against the real frame size,
because d10's first pass placed crops from a downscaled preview.
"""
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image

from house_style import BG0, BG1, BLUE, INK, RED, WHITE, YELLOW, DISPLAY_I, T, paste, slab

NEAREST, LANCZOS = Image.NEAREST, Image.LANCZOS


def vframe(video, n, path):
    """Frame n (0-based decode index) of a video, cached at path."""
    path = Path(path)
    if not path.exists():
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(video), "-vf", f"select=eq(n\\,{n})",
                        "-fps_mode", "passthrough", "-frames:v", "1", str(path)], check=True)
    return Image.open(path).convert("RGB")


def dframe(folder, n, width=None):
    """Frame n of a numbered PNG folder (0000.png, 00000.png ...)."""
    folder = Path(folder)
    for w in ([width] if width else [4, 5, 6, 7]):
        p = folder / f"{n:0{w}d}.png"
        if p.exists():
            return Image.open(p).convert("RGB")
    raise FileNotFoundError(f"{folder} frame {n}")


def cut(im, box, size, resample=NEAREST):
    """Crop box (x0, y0, x1, y1) from the full-resolution frame and scale to size. Refuses boxes off the frame."""
    x0, y0, x1, y1 = box
    assert 0 <= x0 < x1 <= im.width and 0 <= y0 < y1 <= im.height, (box, im.size)
    return im.crop(box).resize(size, resample)


def label(im, text, x, y, colour=YELLOW, ink=INK, size=48, right=False):
    """A house plate (leaning slab, display italic) on a PIL image, top-left at x, y (top-right if right)."""
    c = np.asarray(im, np.float32).copy()
    t = T(text, size, ink, DISPLAY_I, stroke=0, shadow=0)
    p = slab(t.shape[1] + 50, t.shape[0] + 6, colour)
    if right:
        x -= p.shape[1]
    paste(c, p, x, y, 1)
    paste(c, t, x + 30, y + 3, 1)
    return Image.fromarray(np.clip(c, 0, 255).astype(np.uint8))


def row(panels, size=(1920, 1080), gap=12, ground=INK):
    """Side-by-side panels (already sized to the same height) on a navy ground with yellow gutters."""
    out = Image.new("RGB", size, ground)
    x = 0
    for k, p in enumerate(panels):
        out.paste(p, (x, (size[1] - p.height) // 2))
        x += p.width
        if k < len(panels) - 1:
            out.paste(Image.new("RGB", (gap, size[1]), YELLOW), (x, 0))
            x += gap
    assert x == size[0], (x, size)
    return out


def stack(panels, size=(1080, 1920), top=508, gap=12, ground=INK):
    """Panels stacked under the portrait header (which covers rows 0..top), yellow rules between them."""
    out = Image.new("RGB", size, ground)
    y = top
    for k, p in enumerate(panels):
        out.paste(p, ((size[0] - p.width) // 2, y))
        y += p.height
        if k < len(panels) - 1:
            out.paste(Image.new("RGB", (size[0], gap), YELLOW), (0, y))
            y += gap
    assert y <= size[1], (y, size)
    return out


def native(im, scale):
    """The native picture of an integer-upscaled recording (centre sample of each scale x scale block)."""
    assert im.width % scale == 0 and im.height % scale == 0, (im.size, scale)
    return im.resize((im.width // scale, im.height // scale), NEAREST)


def grid(panes, size=(1920, 1080), gap=12):
    """Four 960x540 panes in a 2x2 grid with yellow gutters (each pane loses gap/2 at its inner edges)."""
    out = Image.new("RGB", size, YELLOW)
    h = gap // 2
    for k, p in enumerate(panes):
        assert p.size == (960, 540), p.size
        cx, cy = k % 2, k // 2
        box = (h if cx else 0, h if cy else 0, 960 if cx else 960 - h, 540 if cy else 540 - h)
        out.paste(p.crop(box), (cx * 960 + box[0], cy * 540 + box[1]))
    return out


def stripes(size=(1920, 1080)):
    """The house stripe backdrop (as thumb_grid.py and the in-video framed shots)."""
    w, h = size
    ys, xs = np.mgrid[0:h, 0:w]
    m = (((xs + ys * 0.6) // 64) % 2)[..., None]
    return Image.fromarray(np.where(m > 0, np.array(BG1), np.array(BG0)).astype(np.uint8))


def framed(pic, x, y, size=(1920, 1080), rule=8):
    """A picture on the stripe backdrop with a yellow rule, top-left at x, y: footage clear of the bottom plates."""
    out = stripes(size)
    out.paste(Image.new("RGB", (pic.width + 2 * rule, pic.height + 2 * rule), YELLOW), (x - rule, y - rule))
    out.paste(pic, (x, y))
    return out


def save(im, path):
    im.save(path, optimize=True)
    return str(path)


def contact(out):
    """contact.png: the three landscapes at 960x540 in a 2x2 grid, the portrait at 540x960 beside them."""
    out = Path(out)
    sheet = Image.new("RGB", (2460, 1080), (255, 255, 255))
    for k, v in enumerate("abc"):
        im = Image.open(out / f"thumb-16x9-{v}.png").convert("RGB").resize((960, 540), LANCZOS)
        sheet.paste(im, ((k % 2) * 960, (k // 2) * 540))
    sheet.paste(Image.open(out / "thumb-9x16.png").convert("RGB").resize((540, 960), LANCZOS), (1920, 0))
    sheet.save(out / "contact.png", optimize=True)
