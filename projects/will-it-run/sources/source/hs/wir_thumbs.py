"""Will It Run? showcase thumbnails, 27 December 2026. usage: wir_thumbs.py OUT_DIR
Backgrounds are caption-free 400x224 frames of the film's own takes, NEAREST so pixels stay square.
16:9 a: an imp from DEMO1 beside Sonic in Angel Island; b: Green Hill; c: Sonic's last hit in the Death Egg.
9:16 a: a Doom imp over Green Hill; b: Angel Island over the Rhinobot; c: Coconuts over the two Mecha Sonics.
All six go to A/B testing; none is picked."""
import sys
from pathlib import Path
import numpy as np
import thumbnail as tb
from PIL import Image
from thumb_util import cut, dframe, save, stack
CAP = "/home/farrell/scratch/agent-tmp/runtime/task-Mq6nESEW/cap/"
TAG = "MOD SHOWCASE"
take = lambda name, n: dframe(CAP + name + "/frames", n, 5)
WIDE = (1, 0, 399, 224)
def split(a, xa, b, xb):
    """Left half from a centred on native x xa, right half from b on xb; rows 8-192 leave out the message line and the status bar."""
    sq = lambda im, x: np.asarray(cut(im, (x - 92, 8, x + 92, 192), (1080, 1080)), np.float32)
    o = np.zeros((1080, 1920, 3), np.float32); l, r = o.copy(), o.copy()
    l[:, :1080] = sq(a, xa); r[:, 840:] = sq(b, xb); a, b = l, r
    ys, xs = np.mgrid[0:1080, 0:1920]; e = xs - (960 + 0.22 * (540 - ys))
    o = np.where((e < 0)[..., None], a, b)
    for lo, hi, c in ((-14, -8, (14, 20, 52)), (-8, 8, (255, 206, 32)), (8, 14, (226, 32, 40))): o[(e >= lo) & (e < hi)] = c
    return Image.fromarray(o.astype(np.uint8))
if __name__ == "__main__":
    out = Path(sys.argv[1]); w = out / "bg"; w.mkdir(parents=True, exist_ok=True)
    a = save(split(take("t-d1a-doom", 108), 128, take("x-d2-sonic", 1302), 205), w / "a.png")
    b = save(cut(take("x-hero", 386), WIDE, (1920, 1080)), w / "b.png")
    c = save(cut(take("u-e1m8", 2193), (40, 0, 360, 180), (1920, 1080)), w / "c.png")
    for v, bg, l in (("a", a, "CAN IT RUN DOOM?"), ("b", b, "DOOM. WITH SONIC."), ("c", c, "SONIC PLAYS DOOM")):
        tb.landscape_light(bg, TAG, l).save(out / f"thumb-16x9-{v}.png", optimize=True)
    pan = lambda p: cut(take(*p[:2]), (p[2], 8, p[2] + 287, 192), (1080, 692))
    for v, x, y, l1, l2 in (("a", ("t-d3-doom", 74, 56), ("x-hero", 386, 56), "CAN IT RUN DOOM?", "YES. WITH SONIC."),
                            ("b", ("x-d2-sonic", 1302, 56), ("x-d2-sonic", 78, 108), "DOOM'S DEMONS ARE", "RHINOBOTS"),
                            ("c", ("u-d1-sonic", 102, 56), ("u-e1m8", 2024, 112), "DOOM, BUT EVERY ENEMY", "IS A BADNIK")):
        bg = save(stack([pan(x), pan(y)]), w / f"p{v}.png")
        tb.portrait(bg, TAG, l1, l2).save(out / f"thumb-9x16-{v}.png", optimize=True)
    sheet = Image.new("RGB", (1920 + 3 * 540 + 40, 1080), (255, 255, 255))
    for k, v in enumerate("abc"):
        sheet.paste(Image.open(out / f"thumb-16x9-{v}.png").convert("RGB").resize((960, 540)), ((k % 2) * 960, (k // 2) * 540))
        sheet.paste(Image.open(out / f"thumb-9x16-{v}.png").convert("RGB").resize((540, 960)), (1940 + k * 540, 0))
    sheet.save(out / "thumbnails-contact.png", optimize=True)
