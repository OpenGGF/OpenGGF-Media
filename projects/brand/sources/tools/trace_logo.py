"""trace_logo.py: a first-pass vector trace of a wordmark drawing.

    .venv/bin/python tools/trace_logo.py logo-c-quills [more names]   # → out/art/vector/<name>.svg and -check.png

Takes a drawing from out/art/sol/ (flat colours on magenta), removes the background, reduces it to a handful of
flat colours so no soft edge pixels are left, snaps those to the brand colours where they are close, and traces
the result with potrace, one layer per colour. The check picture is the drawing above the traced SVG, both on the film's ink.

It is a machine trace: good for judging whether a concept survives as flat shapes, and a starting point for
redrawing. A release wordmark wants its curves cleaned by hand.
"""
import os
import subprocess
import sys

import numpy as np
import potrace
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BRAND = {'white': (255, 255, 255), 'yellow': (255, 216, 31), 'cobalt': (47, 107, 255), 'azure': (61, 139, 255),
         'navy': (16, 26, 74), 'ink': (14, 14, 16)}


def flatten(name, colours=6):
    """The drawing as RGBA with at most `colours` flat colours and a hard-edged background."""
    rgb = np.asarray(Image.open(f'{ROOT}/out/art/sol/{name}.png').convert('RGB')).astype(np.int16)
    far = np.abs(rgb - rgb[4, 4]).sum(2)
    from scipy import ndimage
    regions, count = ndimage.label(far < 220)
    exact = ndimage.mean(far < 40, regions, np.arange(1, count + 1))
    back = np.isin(regions, np.flatnonzero(exact > 0.2) + 1) & (far < 150)        # a hard edge half way up the soft one
    solid = Image.fromarray(np.where(back[..., None], 0, rgb).astype(np.uint8), 'RGB')
    # the palette comes from pixels well inside the shapes, so soft edges do not invent colours
    inside = ndimage.binary_erosion(~back, iterations=4)
    sample = Image.fromarray(rgb[inside].reshape(-1, 1, 3).astype(np.uint8), 'RGB').quantize(colours, dither=Image.Dither.NONE)
    palette = np.array(sample.getpalette()[:colours * 3]).reshape(-1, 3)
    snapped, used = [], []
    for c in palette:
        key, d = min(((k, int(np.abs(np.array(v) - c).sum())) for k, v in BRAND.items()), key=lambda kv: kv[1])
        snapped.append(BRAND[key] if d < 110 else tuple(int(x) for x in c))
        used.append(key if d < 110 else '#%02x%02x%02x' % tuple(int(x) for x in c))
    a = np.asarray(solid).astype(np.int32)
    nearest = np.abs(a[:, :, None, :] - palette[None, None, :, :]).sum(3).argmin(2)
    flat = np.array(snapped, np.uint8)[nearest]
    out = np.dstack([flat, np.where(back, 0, 255).astype(np.uint8)])
    return Image.fromarray(out, 'RGBA'), sorted(set(used))


def trace(name):
    """Each flat colour becomes one layer, outermost first; a layer covers its own colour and every layer above
    it, so no gaps open between neighbours. Curves are potrace's."""
    from scipy import ndimage
    os.makedirs(f'{ROOT}/out/art/vector', exist_ok=True)
    flat, used = flatten(name)
    box = flat.getchannel('A').getbbox()
    flat = flat.crop((max(0, box[0] - 20), max(0, box[1] - 20), min(flat.width, box[2] + 20), min(flat.height, box[3] + 20)))
    a = np.asarray(flat)
    solid = a[..., 3] > 0
    depth = ndimage.distance_transform_edt(solid)               # how far inside the silhouette each pixel is
    colours = [tuple(c) for c in np.unique(a[solid][:, :3], axis=0)]
    masks = {c: solid & (a[..., :3] == c).all(2) for c in colours}
    colours = [c for c in colours if masks[c].sum() > 200]
    colours.sort(key=lambda c: np.median(depth[masks[c]]))      # the shadow and outline lie nearest the edge
    paths, above = [], np.zeros_like(solid)
    for c in reversed(colours):                                 # build the unions from the top layer down
        above = above | masks[c]
        d = []
        for curve in potrace.Bitmap(~above).trace(turdsize=30, alphamax=1.0, opticurve=True, opttolerance=0.4):   # it traces False
            d.append(f'M{curve.start_point.x:.1f},{curve.start_point.y:.1f}')
            for seg in curve.segments:
                if seg.is_corner:
                    d.append(f'L{seg.c.x:.1f},{seg.c.y:.1f}L{seg.end_point.x:.1f},{seg.end_point.y:.1f}')
                else:
                    d.append(f'C{seg.c1.x:.1f},{seg.c1.y:.1f} {seg.c2.x:.1f},{seg.c2.y:.1f} {seg.end_point.x:.1f},{seg.end_point.y:.1f}')
            d.append('Z')
        paths.append('<path fill="#%02x%02x%02x" fill-rule="evenodd" d="%s"/>' % (*c, ''.join(d)))
    svg = f'{ROOT}/out/art/vector/{name}.svg'
    text = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {flat.width} {flat.height}">\n'
            + '\n'.join(reversed(paths)) + '\n</svg>\n')
    open(svg, 'w').write(text)
    import io
    back = subprocess.run(['rsvg-convert', '-w', str(flat.width), svg], capture_output=True, check=True).stdout
    traced = Image.open(io.BytesIO(back)).convert('RGBA')
    agree = (np.asarray(traced)[..., :3].astype(int) - a[..., :3]).__abs__().sum(2)[solid] < 60
    check = Image.new('RGB', (flat.width, flat.height * 2 + 10), (14, 14, 16))
    from animatic import cutout
    drawn = cutout(name)
    check.paste(drawn, ((flat.width - drawn.width) // 2, (flat.height - drawn.height) // 2), drawn)
    check.paste(traced, (0, flat.height + 10), traced)
    check.save(f'{ROOT}/out/art/vector/{name}-check.png')
    segments = text.count('C') + text.count('L')
    print(f'{svg}: {len(paths)} layers, {segments} segments, {len(text) // 1024} KB, colours {", ".join(used)}; '
          f'{agree.mean() * 100:.1f}% of the drawing\'s pixels keep their colour')


if __name__ == '__main__':
    sys.argv, names = sys.argv[:1], sys.argv[1:]
    for n in names:
        trace(n)
