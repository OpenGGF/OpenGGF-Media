"""wordmark.py: the OpenGGF wordmark as vector artwork, and its flourish for the film.

    .venv/bin/python tools/wordmark.py            # → out/art/vector/openggf-wordmark*.svg, a check sheet, a preview,
                                                  #   and the profile picture in out/art/avatar/

Two things come out of it.

The wordmark (the logo, for use anywhere): white "Open", yellow "GGF", a cobalt outline and a hard shadow. Only the
letters come from Sol's concept `vec-c-quills-cobalt`, and they are redrawn from it, not merely traced
(wordmark_clean.py): straight edges are true lines, level and upright where they were nearly so and sharing heights
across letters; corners are sharp or one radius of round; the O, its counter and the p's bowl are exact ovals; both
Gs are one drawing; curves are a few fitted pieces with points at their extremes. The outline is a round-joined
stroke of the letters and the shadow is the same shape moved down and right, so both are exact and even. Where
the outline encloses a gap (the middle of the O, the notch of each G) the gap is filled with the shadow colour,
then the O's middle is cut through to the background, leaving a rim of outline (svg's `hollow`).

The flourish (the film and promotional material only): three quills on the O, traced from the same concept as one
shape, and twin tails off the F, traced from `vec-c-quills-tails` and fitted to this F. They are separate shapes
under the letters, and they move in three ways. In: the quills spin up from behind the O like a saw blade and the
tails unfurl from behind the F, overshooting and settling. Idle: each quill bends on its own as if in a breeze and the
tails rise and fall, in a loop of LOOP frames that repeats exactly. Out: the tails curl away and the quills spin
on and shrink back behind the O, leaving the wordmark. `frame(t, width, out_at)` is the artwork t frames (60 a
second) in. The wordmark itself never carries them when it stands still outside the film.

Colours are the film's: white, yellow #FFD81F, cobalt #2F6BFF and a dark cobalt for the shadow.
"""
import io
import math
import re
import os
import subprocess
import sys

import numpy as np
import potrace
from PIL import Image
from scipy import ndimage

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import trace_logo as T          # noqa: E402
import wordmark_clean as C      # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = f'{ROOT}/out/art/vector'
WHITE, YELLOW, COBALT, SHADOW = '#ffffff', '#ffd81f', '#2f6bff', '#0c32a4'


def path(mask, turd=40):
    """A filled region as SVG path data (potrace curves; it traces False, hence the inversion)."""
    d = []
    for curve in potrace.Bitmap(~mask).trace(turdsize=turd, alphamax=1.0, opticurve=True, opttolerance=0.4):
        d.append(f'M{curve.start_point.x:.1f},{curve.start_point.y:.1f}')
        for seg in curve.segments:
            if seg.is_corner:
                d.append(f'L{seg.c.x:.1f},{seg.c.y:.1f}L{seg.end_point.x:.1f},{seg.end_point.y:.1f}')
            else:
                d.append(f'C{seg.c1.x:.1f},{seg.c1.y:.1f} {seg.c2.x:.1f},{seg.c2.y:.1f} {seg.end_point.x:.1f},{seg.end_point.y:.1f}')
        d.append('Z')
    return ''.join(d)


def colour_masks(name):
    flat, _ = T.flatten(name)
    a = np.asarray(flat)
    solid = a[..., 3] > 0
    white = solid & (a[..., :3] == 255).all(2)
    yellow = solid & (a[..., :3] == T.BRAND['yellow']).all(2)
    blue = solid & ((a[..., :3] == T.BRAND['cobalt']).all(2) | (a[..., :3] == T.BRAND['azure']).all(2))
    return solid, white, yellow, blue


def letters_of(white, yellow):
    """The seven letters' boxes, left to right: (x0, x1, y0, y1), from the white and yellow regions."""
    lab, _ = ndimage.label(white | yellow)
    boxes = [(o[1].start, o[1].stop, o[0].start, o[0].stop, k + 1) for k, o in enumerate(ndimage.find_objects(lab))
             if (lab[o] == k + 1).sum() > 3000]
    return lab, sorted(boxes)


def soft(name, mask):
    """How much of each pixel of a concept belongs to the letters in `mask`, 0..1, from the picture's own soft edges
    (letters are white or yellow, both full red; the outline round them has little red)."""
    rgb = np.asarray(Image.open(f'{ROOT}/out/art/sol/{name}.png').convert('RGB')).astype(np.float32)
    inside = float(np.median(rgb[..., 0][ndimage.binary_erosion(mask, iterations=4)]))
    ring = ndimage.binary_dilation(mask, iterations=7) & ~ndimage.binary_dilation(mask, iterations=3)
    outside = float(np.median(rgb[..., 0][ring]))
    alpha = np.clip((rgb[..., 0] - outside) / (inside - outside), 0, 1)
    alpha[~ndimage.binary_dilation(mask, iterations=4)] = 0
    return alpha


def letters_drawn(name, lab, letters):
    """The seven letters as clean contours: {'O': [...], 'p': ..., 'G1': ..., 'G2': ..., 'F': ...}, and notes on
    what was done. Both Gs are one drawing, made from the average of the two in the concept."""
    alpha = soft(name, np.isin(lab, [b[4] for b in letters]))
    only = lambda b: alpha * ndimage.binary_dilation(lab == b[4], iterations=4)       # noqa: E731
    g1, g2 = only(letters[4]), only(letters[5])
    nominal = letters[5][0] - letters[4][0]
    overlap, sx, sy = max((float(np.minimum(g1, np.roll(g2, (-dy, -dx), (0, 1))).sum()), dx, dy)
                          for dx in range(nominal - 5, nominal + 6) for dy in range(-3, 4))
    g = (g1 + np.roll(g2, (-sy, -sx), (0, 1))) / 2
    drafts, sources, owner = [], [], []
    for key, picture in (('O', only(letters[0])), ('p', only(letters[1])), ('e', only(letters[2])), ('n', only(letters[3])),
                         ('G', g), ('F', only(letters[6]))):
        d, src = C.shapes(picture, tol=1.0)                     # curves within one unit of the edge (a third of 1% of the cap height)
        drafts += d
        sources += src
        owner += [key] * len(d)
    heights = C.share_heights(drafts)
    for d in drafts:
        if 'lines' in d:
            C.plan_joins(d)
    radii = C.share_radii(drafts)
    contours, notes = C.drawn(drafts, sources)
    out = {key: [c for c, o in zip(contours, owner) if o == key] for key in dict.fromkeys(owner)}
    ovals = [n['oval'] for n, o in zip(notes, owner) if o == 'O' and n['oval']]
    if len(ovals) == 2:                                         # the O and its counter share one centre
        (cx, cy, rx, ry, k, _), (_, _, rx2, ry2, k2, _) = sorted(ovals, key=lambda v: -v[2])
        big, small = sorted(out['O'], key=lambda c: -abs(C.area(c)))
        out['O'] = [C.oval(cx, cy, rx, ry, k, C.area(big) > 0), C.oval(cx, cy, rx2, ry2, k2, C.area(small) > 0)]
    out['G1'] = out.pop('G')
    out['G2'] = C.shifted(out['G1'], sx, 0)                     # at the same height: the concept's two differ by a pixel at most
    info = {'heights': heights, 'radii': radii, 'g_shift': (sx, sy), 'g_overlap': overlap / float(np.maximum(g1, 1e-9).sum()),
            'worst': max(n['miss'][0] for n in notes), 'ovals': [n['oval'] for n in notes if n['oval']]}
    return out, info


def organic(mask, blur=3.0, tol=1.6):
    """A hand-drawn shape (a quill, a tail) as one smooth contour of few curves: its edge is smoothed more than a
    letter's and followed more loosely, and only a real point (a quill's tip) is kept as a corner."""
    d, src = C.shapes(mask.astype(np.float32), straight=False, blur=blur, tol=tol, sharp=60.0, keep=12.0)
    k = int(np.argmax([len(p) for p in src]))
    return C.drawn([d[k]], [src[k]], ovals=False)[0]


def build():
    """Everything the artwork is made of, in the base concept's pixel coordinates."""
    solid, white, yellow, blue = colour_masks('vec-c-quills-cobalt')
    lab, boxes = letters_of(white, yellow)
    letters = boxes[:7]
    letter_mask = np.isin(lab, [b[4] for b in letters])
    o, f = letters[0], letters[6]
    drawn, info = letters_drawn('vec-c-quills-cobalt', lab, letters)
    raw = (path(white & letter_mask) + path(yellow & letter_mask))
    info['before'] = (raw.count('C'), raw.count('L') // 2)
    ocx, ocy = (drawn['O'][0]['pts'][0][0] + drawn['O'][0]['pts'][2][0]) / 2, (drawn['O'][0]['pts'][1][1] + drawn['O'][0]['pts'][3][1]) / 2
    away = ndimage.distance_transform_edt(~letter_mask)
    # outline width: how far the outline reaches from the letters where nothing else is going on (right of the O,
    # above the letters' middle, so neither quills nor the shadow are in the measurement)
    ys, xs = np.nonzero(solid & ~letter_mask)
    clean = (xs > o[1] + 20) & (ys < ocy)
    width = round(float(np.percentile(away[ys[clean], xs[clean]], 97)))
    # shadow offset: how much further the whole silhouette reaches right and down than the outlined letters would
    outlined = away <= width
    oy, ox = np.nonzero(outlined)
    sy, sx = np.nonzero(solid)
    dx, dy = float(sx.max() - ox.max()), float(sy.max() - oy.max())
    # quills: what stands out beyond the outline to the left of the O, plus a little overlap back under the O
    xx = np.arange(solid.shape[1])[None, :]
    spikes = blue & (away > width + 3) & (xx < ocx)             # blue only: the drawn shadow is left out
    spikes = ndimage.binary_opening(spikes, iterations=3)
    lab2, n = ndimage.label(spikes)
    sizes = ndimage.sum(spikes, lab2, np.arange(1, n + 1))
    spikes = np.isin(lab2, np.flatnonzero(sizes > 1500) + 1)
    # reach back through the outline band, so no gap opens between the quills and the O they come from
    quills = ndimage.binary_dilation(spikes, iterations=int(width) + 6) & blue & (xx < ocx) | spikes
    # each quill as its own shape, so each can sway on its own: split where the silhouette comes nearest the O
    yy = np.arange(solid.shape[0])[:, None]
    phi = np.degrees(np.arctan2(yy - ocy, -(xx - ocx)))         # 0 is straight left of the O; positive is below
    rad = np.hypot(xx - ocx, yy - ocy)
    angles = np.arange(-150, 151)
    reach = np.array([rad[spikes & (np.abs(phi - a) < 1.5)].max(initial=0.0) for a in angles])
    reach = np.convolve(reach, np.ones(5) / 5, mode='same')
    peaks = [i for i in range(3, len(angles) - 3) if reach[i] > 0 and reach[i] == reach[i - 3:i + 4].max()
             and reach[i] > 0.6 * reach.max()]
    peaks = [i for j, i in enumerate(peaks) if j == 0 or i - peaks[j - 1] > 12]
    cuts = [-181.0] + [float(angles[a + int(np.argmin(reach[a:b]))]) for a, b in zip(peaks, peaks[1:])] + [181.0]
    # The quills are one shape, the crest, and stay one. (Until 2026-11-13 they were cut into three along straight
    # lines from the O so that each could turn on its own. But they sweep back like a saw's teeth, so those cuts ran
    # through the blades, and whenever two pieces moved apart a corner of one showed in the notch between them:
    # "artifacting between the curves", in the user's words. Now the idle motion bends the one outline: see breeze().)
    # What is kept from the cuts is where each quill's tip is, which sets how far out of step each sways.
    tips = []
    for lo, hi in zip(cuts, cuts[1:]):
        one = spikes & (phi >= lo) & (phi < hi)
        if one.sum() > 800:
            at = np.unravel_index(np.argmax(np.where(one, rad, 0)), rad.shape)
            tips.append((float(phi[at]), float(rad[at])))
    open_d = C.to_path(drawn['O'] + drawn['p'] + drawn['e'] + drawn['n'])
    ggf_d = C.to_path(drawn['G1'] + drawn['G2'] + drawn['F'])
    quill_d = [C.to_path(organic(quills))]
    info['after'] = ((open_d + ggf_d).count('C'), (open_d + ggf_d).count('L'))
    parts = dict(open=open_d, ggf=ggf_d, quills=quill_d, info=info,
                 tips=tips, width=float(width), dx=dx, dy=dy, o=(ocx, ocy), hole=min(o[1] - o[0], o[3] - o[2]) / 2 * 0.36,
                 size=solid.shape[::-1], f=f)

    # where the outline closes round a gap (the O's middle, each G's notch), the gap is filled, so nothing shows through
    probe = render(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {solid.shape[1]} {solid.shape[0]}">'
                   f'<path fill="#000" stroke="#000" stroke-width="{2 * width}" stroke-linejoin="round" d="{open_d + ggf_d}"/></svg>',
                   solid.shape[1])
    covered = np.asarray(probe.getchannel('A')) > 128
    gaps = ndimage.binary_fill_holes(covered) & ~covered
    parts['wells'] = path(ndimage.binary_dilation(gaps, iterations=4), turd=4) if gaps.any() else ''
    info['wells'] = int(ndimage.label(gaps)[1])

    # tails, from the other concept, fitted to this F by its height, right edge and middle
    solid_t, white_t, yellow_t, _ = colour_masks('vec-c-quills-tails')
    lab_t, boxes_t = letters_of(white_t, yellow_t)
    f_t = sorted(boxes_t[:7])[6] if len(boxes_t) >= 9 else boxes_t[6]
    tails = [b for b in boxes_t if b[0] > f_t[0] and b != f_t and b[4] != f_t[4]]
    tails = sorted(tails, key=lambda b: b[2])[:2]                     # upper tail first
    f_new = C.fine({'pts': drawn['F'][0]['pts'], 'segs': drawn['F'][0]['segs']})
    k = (f_new[:, 1].max() - f_new[:, 1].min()) / (f_t[3] - f_t[2])
    tx, ty = f_new[:, 0].max() - k * f_t[1], (f_new[:, 1].max() + f_new[:, 1].min()) / 2 - k * (f_t[2] + f_t[3]) / 2
    f_body = ndimage.binary_dilation(lab_t == f_t[4], iterations=12)
    f_zone = ndimage.binary_dilation(lab_t == f_t[4], iterations=40) & ((~white_t & ~yellow_t) | (lab_t == f_t[4]))    # the F and its outline in that concept
    parts['tails'] = []
    for b in tails:
        body = lab_t == b[4]
        tip = body & white_t
        joint = body & f_body                                        # where the tail meets the F: its pivot
        py, px = np.nonzero(joint if joint.sum() else body)
        pivot = (k * px.mean() + tx, k * py.mean() + ty) if joint.sum() else (k * b[0] + tx, k * (b[2] + b[3]) / 2 + ty)
        # the tip is drawn a little past the tail's edge and clipped to the tail, so the two edges are one edge
        beyond = tip | (ndimage.binary_dilation(tip, iterations=8) & ~body)
        # the tail runs on under the F's outline, so the edge it had against the F in the concept is never seen
        under = body | (ndimage.binary_dilation(body, iterations=30) & f_zone)
        parts['tails'].append(dict(body=C.to_path(organic(under)), tip=C.to_path(organic(beyond)), pivot=pivot))
    parts['tail_fit'] = (k, tx, ty)
    return parts


def spring(t, period=22.0, damping=0.14):
    """0 → 1 from t = 0, overshooting and settling (a damped spring); t in frames."""
    if t <= 0:
        return 0.0
    w = 2 * math.pi / period
    return 1 - math.exp(-damping * t) * (math.cos(w * t) + damping / w * math.sin(w * t))


def smooth(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


TAIL_SIZE = 0.87        # the tails against the size they were drawn at beside the F (the owner: 10 to 15% smaller)
TAIL_EDGE = 0.68        # their outline against the letters' (the owner: too strong, and by more than that)
TAIL_GAP = 9.0          # how much further off the letters than the outline the tails' own colours keep
QUILLS_AT, TAILS_AT, SETTLED = 8, 26, 84        # frames into the flourish: when each part starts, and when all is still
LOOP = 240              # the idle motion repeats exactly every LOOP frames
OUT_FRAMES = 36         # the exit, from its first frame to the bare wordmark
BIG = (-700, -500, 3400, 1300)       # a canvas far larger than the artwork, for measuring it


def pose(p, t, out_at=None, steady=False, rest=False):
    """Where every moving part is on frame t: per quill (turn in degrees about the O, scale, shown) and per tail
    (turn about the point where it meets the F, scale, shown).
    rest: settled and still. steady: the idle motion alone at full strength, for the loop. Otherwise the entry from
    t = 0 with the idle motion fading in as the entry settles and, from out_at, the exit."""
    still = rest or steady
    q = 1.0 if still else spring(t - QUILLS_AT, 26, 0.13)
    gain = 0.0 if rest else 1.0 if steady else smooth((t - 0.55 * SETTLED) / (0.6 * SETTLED))
    since = -1.0 if out_at is None or still else t - out_at
    gone = smooth((since - 8) / (OUT_FRAMES - 8)) ** 1.5 if since > 0 else 0.0       # the quills leave last
    turn = -300 * (1 - min(1.0, q)) + 84 * (q - min(1.0, q)) + 300 * gone
    scale = 0.42 + 0.58 * q * (1 - gone)
    quills = [(turn, scale, (still or t > QUILLS_AT) and gone < 1)]       # the crest: one shape, spun in and out as one
    tails = []
    for j in range(len(p['tails'])):
        v = 1.0 if still else spring(t - TAILS_AT - 6 * j, 24, 0.12)
        curl = smooth((since - 5 * j) / 22) ** 1.5 if since > 0 else 0.0
        v *= 1 - curl
        swing = 4.0 * math.sin(2 * math.pi * 2 * t / LOOP + 0.8 * j + 0.5)       # up and down, the two a little apart
        tails.append((-85 * (1 - v) + gain * (1 - curl) * swing, max(0.0, v) * TAIL_SIZE, v > 0.004))
    return quills, tails, gain * (1 - gone)


_PAIR = re.compile(r'(-?\d+(?:\.\d+)?),(-?\d+(?:\.\d+)?)')


def breeze(p, d, t, strength):
    """The crest's outline on frame t of the idle motion: every point of it turned a little about the O. Nothing at
    the O's own outline, so the roots and the notches between the quills stay put, and all of it from four fifths
    of the way out to a tip: the quills bend, they do not hinge. Each sways out of step with the next (a slow sway
    and a quicker flutter, as before), and since it is one outline bent smoothly there is no seam to open."""
    if strength <= 0:
        return d
    ocx, ocy = p['o']
    r0, r1 = p['hole'] / 0.36 + p['width'], 0.8 * max(r for _, r in p['tips'])
    angles = [a for a, _ in p['tips']]

    def move(m):
        x, y = float(m[1]) - ocx, float(m[2]) - ocy
        r = math.hypot(x, y)
        j = float(np.interp(math.degrees(math.atan2(y, -x)), angles, range(len(angles))))      # which quill, as a fraction
        a = strength * smooth((r - r0) / (r1 - r0)) * (3.2 * math.sin(2 * math.pi * 2 * t / LOOP + 0.9 * j)
                                                       + 1.3 * math.sin(2 * math.pi * 5 * t / LOOP + 1.7 * j))
        c, sn = math.cos(math.radians(a)), math.sin(math.radians(a))
        return f'{ocx + x * c - y * sn:.2f},{ocy + x * sn + y * c:.2f}'
    return _PAIR.sub(move, d)


def transforms(p, state, css=False):
    """The pose as transform strings (SVG attribute syntax, or CSS)."""
    ocx, ocy = p['o']
    k, tx, ty = p['tail_fit']
    u, d, sep = ('px', 'deg', ', ') if css else ('', '', ',')
    quills = [f'translate({ocx:.1f}{u}{sep}{ocy:.1f}{u}) rotate({a:.2f}{d}) scale({sc:.4f}) translate({-ocx:.1f}{u}{sep}{-ocy:.1f}{u})'
              for a, sc, _ in state[0]]
    tails = [f'translate({t["pivot"][0]:.1f}{u}{sep}{t["pivot"][1]:.1f}{u}) rotate({a:.2f}{d}) scale({sc:.4f}) '
             f'translate({-t["pivot"][0]:.1f}{u}{sep}{-t["pivot"][1]:.1f}{u}) translate({tx:.2f}{u}{sep}{ty:.2f}{u}) scale({k:.5f})'
             for t, (a, sc, _) in zip(p['tails'], state[1])]
    return quills, tails


def svg(p, t=None, plain=False, view=None, out_at=None, steady=False, classes=False, hollow=True, rim=0.75):
    """The artwork as SVG. plain: the wordmark alone. t: frames into the flourish (None: settled and still).
    steady: the idle loop's frame t. view: the box shown, in the base concept's pixels. classes: name each moving
    part (quill0.., tail0..) so a style sheet can animate it. hollow: the O's middle is cut through, so whatever is
    behind the artwork shows in it, leaving a rim of the outline `rim` times as thick as the outline round the outside
    (first for the profile picture, 2026-11-16; then everywhere, the user, 2026-11-19, on the banner's navy O hole:
    "we removed it for the profile pic")."""
    cls = (lambda kind, j: f' class="{kind}{j}"') if classes else (lambda kind, j: '')
    w, dx, dy = p['width'], p['dx'], p['dy']
    ocx, ocy = p['o']
    W, H = p['size']
    stroke = f'stroke="{COBALT}" stroke-width="{2 * w:.1f}" stroke-linejoin="round"'
    dark = f'fill="{SHADOW}" stroke="{SHADOW}" stroke-width="{2 * w:.1f}" stroke-linejoin="round"'
    edge = TAIL_EDGE * 2 * w / (p['tail_fit'][0] * TAIL_SIZE)       # in the tail's own units, so it is TAIL_EDGE of the letters' on screen
    letters = p['open'] + p['ggf']
    state = pose(p, t or 0, out_at, steady, rest=t is None)
    quill_ts, tail_ts = transforms(p, state)
    crest = [breeze(p, d, t or 0, state[2]) for d in p['quills']]
    x0, y0, x1, y1 = view or box(p, not plain)
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{x0:.0f} {y0:.0f} {x1 - x0:.0f} {y1 - y0:.0f}">']
    hole = []
    if hollow and p['open']:
        counter = [float(v) for v in re.findall(r'-?\d+(?:\.\d+)?', re.findall(r'M[^M]*', p['open'])[1])]
        r = (max(counter[0::2]) - min(counter[0::2])) / 2 - rim * w      # the O's opening as drawn, less the rim
        hole = [f'<defs><mask id="o-hollow" maskUnits="userSpaceOnUse" x="{-W}" y="{-H}" width="{3 * W}" height="{3 * H}">'
                f'<rect x="{-W}" y="{-H}" width="{3 * W}" height="{3 * H}" fill="#fff"/>'
                f'<circle cx="{ocx:.1f}" cy="{ocy:.1f}" r="{r:.1f}" fill="#000"/></mask></defs>', '<g mask="url(#o-hollow)">']
        out.append(hole[0])
    if not plain:
        r = p['hole']
        out.append(f'<defs><clipPath id="not-the-hole"><path clip-rule="evenodd" d="M{-W},{-H}H{2 * W}V{2 * H}H{-W}Z '
                   f'M{ocx - r:.1f},{ocy:.1f}a{r:.1f},{r:.1f} 0 1,0 {2 * r:.1f},0a{r:.1f},{r:.1f} 0 1,0 {-2 * r:.1f},0Z"/></clipPath>'
                   # the tails' yellow and white keep a little further off the letters than the outline reaches, however
                   # the tails move, so their colour never shows in a notch of the outline
                   f'<mask id="off-the-letters" maskUnits="userSpaceOnUse" x="{-W}" y="{-H}" width="{3 * W}" height="{3 * H}">'
                   f'<rect x="{-W}" y="{-H}" width="{3 * W}" height="{3 * H}" fill="#fff"/>'
                   f'<path fill="#000" stroke="#000" stroke-width="{2 * (w + TAIL_GAP):.1f}" stroke-linejoin="round" d="{letters}"/></mask></defs>')
    out.append(f'<g id="shadow" transform="translate({dx:.1f},{dy:.1f})">')
    if not plain:
        out.append('<g clip-path="url(#not-the-hole)">')
        out += [f'<path{cls("quill", j)} transform="{tt}" fill="{SHADOW}" d="{d}"/>'
                for j, (d, tt, (_, _, shown)) in enumerate(zip(crest, quill_ts, state[0])) if shown]
        out.append('</g>')
        out += [f'<path{cls("tail", j)} transform="{tt}" fill="{SHADOW}" stroke="{SHADOW}" stroke-width="{edge:.1f}" stroke-linejoin="round" d="{tail["body"]}"/>'
                for j, (tail, tt, (_, _, shown)) in enumerate(zip(p['tails'], tail_ts, state[1])) if shown]
    # the shadow is cut by the hole where it lies, moved with it, so the rim casts its own crescent into the hole
    out.append(f'<path {dark}{' mask="url(#o-hollow)"' if hole else ""} d="{letters}"/></g>')
    if hole:
        out.append(hole[1])
    wells = f'<path id="wells" fill="{SHADOW}" d="{p["wells"]}"/>' if p['wells'] else ''
    if not plain:
        out.append('<g id="quills" clip-path="url(#not-the-hole)">')
        out += [f'<path{cls("quill", j)} transform="{tt}" fill="{COBALT}" d="{d}"/>'
                for j, (d, tt, (_, _, shown)) in enumerate(zip(crest, quill_ts, state[0])) if shown]
        out.append('</g><g id="tail-edges">')
        out += [f'<path{cls("tail", j)} transform="{tt}" fill="{COBALT}" stroke="{COBALT}" stroke-width="{edge:.1f}" stroke-linejoin="round" d="{tail["body"]}"/>'
                for j, (tail, tt, (_, _, shown)) in enumerate(zip(p['tails'], tail_ts, state[1])) if shown]
        out.append('</g><g id="tails" mask="url(#off-the-letters)">')
        for j, (tail, tt, (_, _, shown)) in enumerate(zip(p['tails'], tail_ts, state[1])):
            if shown:
                out.append(f'<g{cls("tail", j)} transform="{tt}"><clipPath id="tail{j}-shape"><path d="{tail["body"]}"/></clipPath>'
                           f'<path fill="{YELLOW}" d="{tail["body"]}"/>'
                           f'<path fill="{WHITE}" clip-path="url(#tail{j}-shape)" d="{tail["tip"]}"/></g>')
        out.append('</g>')
    out.append(wells)
    out.append(f'<g id="letters"><path fill="{COBALT}" {stroke} d="{letters}"/>'
               f'<path fill="{WHITE}" d="{p["open"]}"/><path fill="{YELLOW}" d="{p["ggf"]}"/></g>')
    if hole:
        out.append('</g>')
    out.append('</svg>')
    return '\n'.join(out)


_BOX = {}


def box(p, flourish):
    """The box the artwork needs: the wordmark's, or the largest the flourish ever reaches (entry, idle and exit),
    so nothing is cut off mid-swing and every frame is the same size."""
    if flourish not in _BOX:
        looks = [dict(plain=True)] if not flourish else (
            [dict()] + [dict(t=t) for t in range(0, SETTLED + 20, 3)] + [dict(t=t, steady=True) for t in range(0, LOOP, 10)])
        x0 = y0 = 1e9
        x1 = y1 = -1e9
        for look in looks:
            im = render(svg(p, view=BIG, **look), (BIG[2] - BIG[0]) // 2)
            b = im.getchannel('A').point(lambda v: 255 if v > 8 else 0).getbbox()
            x0, y0 = min(x0, BIG[0] + 2 * b[0]), min(y0, BIG[1] + 2 * b[1])
            x1, y1 = max(x1, BIG[0] + 2 * b[2]), max(y1, BIG[1] + 2 * b[3])
        _BOX[flourish] = (x0 - 30, y0 - 30, x1 + 30, y1 + 30)
    return _BOX[flourish]


def render(text, width):
    png = subprocess.run(['rsvg-convert', '-w', str(width)], input=text.encode(), capture_output=True, check=True).stdout
    return Image.open(io.BytesIO(png)).convert('RGBA')


_PARTS = []


def parts():
    if not _PARTS:
        _PARTS.append(build())
    return _PARTS[0]


_FRAMES = {}


def frame(t, width, out_at=None):
    """The flourish t frames in, as a picture `width` pixels wide (always the same size, so it can sit still):
    the bare wordmark before it starts, then the entry, then the idle loop for as long as it is left, and from
    out_at the exit, after which it is the bare wordmark again."""
    t = max(0, int(t))
    if out_at is not None and t >= out_at + OUT_FRAMES:
        t, out_at = 0, None                                     # gone: the same picture as before it started
    elif (out_at is None or t < out_at) and t >= SETTLED + 20:
        t = SETTLED + 20 + (t - SETTLED - 20) % LOOP            # in the loop, every LOOP frames look the same
    key = (t, width, out_at if out_at is not None and t >= out_at else None)
    if key not in _FRAMES:
        _FRAMES[key] = render(svg(parts(), t, out_at=key[2]), width)
    return _FRAMES[key]


def plain(width):
    """The wordmark alone, in its own box."""
    return render(svg(parts(), plain=True), width)


def idle(t, width):
    """Frame t of the idle loop on its own; frames t and t + LOOP are identical."""
    return render(svg(parts(), t % LOOP, steady=True), width)


def animated_svg():
    """The flourish as one SVG that plays in a browser: the entry once, then the idle loop for ever (CSS keyframes
    sampled from pose()). The film and its promotion, and since 2026-11-15 the engine's README at the user's word
    ("can we have the new OpenGGF logo with the quills and tails (...animated?) on the github README.md page?").
    A viewer who asks for reduced motion gets the flourish settled and still (the crest's own bend still breathes)."""
    p = parts()
    text = svg(p, classes=True)             # settled and still, each moving part named; the style sheet moves them
    first = SETTLED + 20                                        # the entry runs until the idle motion is at full strength
    css = []

    def animate(name, values_in, values_loop, shown_from):
        steps = list(range(0, first + 1, 2))
        rows = [f'{100 * t / first:.2f}%{{transform:{v};opacity:{1 if t > shown_from else 0}}}' for t, v in zip(steps, values_in)]
        css.append(f'@keyframes {name}-in{{{"".join(rows)}}}')
        loop = list(range(0, LOOP + 1, 4))
        css.append(f'@keyframes {name}-idle{{{"".join(f"{100 * t / LOOP:.2f}%{{transform:{v}}}" for t, v in zip(loop, values_loop))}}}')
        css.append(f'.{name}{{transform-box:view-box;transform-origin:0 0;animation:{name}-in {first / 60:.3f}s linear 1 both,'
                   f'{name}-idle {LOOP / 60:.3f}s linear {first / 60:.3f}s infinite}}')
    entry = [transforms(p, pose(p, t), css=True) for t in range(0, first + 1, 2)]
    cycle = [transforms(p, pose(p, first + t), css=True) for t in range(0, LOOP + 1, 4)]
    for j in range(len(p['quills'])):
        animate(f'quill{j}', [e[0][j] for e in entry], [c[0][j] for c in cycle], QUILLS_AT)
    for j in range(len(p['tails'])):
        animate(f'tail{j}', [e[1][j] for e in entry], [c[1][j] for c in cycle], TAILS_AT + 6 * j)
    # the crest bends, which a transform cannot do: its outline is animated as a shape (entry once, then the loop)
    rest = p['quills'][0]
    bent_in = ';'.join(breeze(p, rest, t, pose(p, t)[2]) for t in range(0, first + 1, 4))
    bent_loop = ';'.join(breeze(p, rest, first + t, 1.0) for t in range(0, LOOP + 1, 8))
    moving = (f'd="{rest}"><animate attributeName="d" dur="{first / 60:.3f}s" fill="freeze" values="{bent_in}"/>'
              f'<animate attributeName="d" begin="{first / 60:.3f}s" dur="{LOOP / 60:.3f}s" repeatCount="indefinite" values="{bent_loop}"/></path>')
    assert text.count(f'd="{rest}"/>') == 2                      # the crest and its shadow
    text = text.replace(f'd="{rest}"/>', moving)
    still = ','.join([f'.quill{j}' for j in range(len(p['quills']))] + [f'.tail{j}' for j in range(len(p['tails']))])
    css.append(f'@media (prefers-reduced-motion:reduce){{{still}{{animation:none}}}}')
    return text.replace('<defs>', f'<style>{"".join(css)}</style><defs>', 1)


def _inner(text):
    """An SVG's contents without its outer tag."""
    return text.split('>', 1)[1].rsplit('</svg>', 1)[0]


def _extent(body):
    """The box of some SVG contents, in the artwork's units, and the drawn pixels' positions (for the reach)."""
    im = render(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{BIG[0]} {BIG[1]} {BIG[2] - BIG[0]} {BIG[3] - BIG[1]}">{body}</svg>',
                (BIG[2] - BIG[0]) // 2)
    a = im.getchannel('A').point(lambda v: 255 if v > 8 else 0)
    b = a.getbbox()
    ys, xs = np.nonzero(np.asarray(a))
    return (BIG[0] + 2 * b[0], BIG[1] + 2 * b[1], BIG[0] + 2 * b[2], BIG[1] + 2 * b[3]), (BIG[0] + 2 * xs, BIG[1] + 2 * ys)


def _smallest_circle(xs, ys):
    """The centre of the smallest circle round the points: the farthest point's distance is convex in the centre, so
    a search that halves its step each time it can't improve finds it."""
    xs, ys = xs.astype(float), ys.astype(float)
    reach = lambda c: float(np.sqrt((xs - c[0]) ** 2 + (ys - c[1]) ** 2).max())
    c, step = [(xs.min() + xs.max()) / 2, (ys.min() + ys.max()) / 2], (xs.max() - xs.min()) / 4
    best = reach(c)
    while step > 0.5:
        moves = [(c[0] + step * dx, c[1] + step * dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1) if dx or dy]
        r, m = min((reach(m), m) for m in moves)
        if r < best:
            best, c = r, list(m)
        else:
            step /= 2
    return c[0], c[1]


def avatar_svg(background=None, margin=0.02, lean=None, hollow=True, rim=0.75, ggf=None, ggf_scale=0.5, gap=0.08, turn=0, ring=None, ring_width=0.06, checker=None, checks=7):
    """The profile picture (the user, 2026-11-16: "a profile/avatar that's the O with quills"): the O of the wordmark
    with its crest, settled and still, centred in a square. Most sites crop a profile picture to a circle, so the
    artwork is fitted inside the circle with `margin` of the side spare. lean None: the circle is the smallest round
    the artwork, so it is as large as the crop allows (the user, 2026-11-16: "as large as possible within the
    circle"); a number moves the middle that far from the artwork's box towards the O's centre instead. hollow: the O's middle
    is cut through, so the background shows in it (filled with the outline and the shadow, as in the wordmark, the O
    alone read as "some sort of monster eye", the user, 2026-11-16); a rim of the outline stays, `rim` times as thick
    as the outline round the outside (a third "doesn't look good"; a whole one closes the hole to a pupil).
    ggf: 'beside', 'tucked' or 'below' adds the wordmark's own GGF at `ggf_scale` of its size, `gap` of the O's height away
    (James Johnstone, 2026-11-16, on the O alone looking like novelty glasses: "following it with a small GGF might
    sort it"); the O's lean is then dropped and the pair is centred. background: a fill colour, or None for
    transparency. The O, its counter and its filled middle are the first two pieces of "Open" and the first well."""
    p = dict(parts())
    o_paths = re.findall(r'M[^M]*', p['open'])[:2]
    wells = re.findall(r'M[^M]*', p['wells'])
    p.update(open=''.join(o_paths), ggf='', wells=wells[0], tails=[])
    body = _inner(svg(p, view=BIG, hollow=hollow, rim=rim))
    if turn:                                    # tilted about the O's centre (positive is clockwise)
        body = f'<g transform="rotate({turn} {p["o"][0]} {p["o"][1]})">{body}</g>'
    (x0, y0, x1, y1), _ = _extent(body)
    if ggf:
        g = dict(parts())
        g.update(open='', wells=''.join(wells[1:]), tails=[])
        g_body = _inner(svg(g, plain=True, view=BIG))
        (gx0, gy0, gx1, gy1), _ = _extent(g_body)
        o_top = p['o'][1] - (p['o'][1] - min(float(v) for v in re.findall(r'-?\d+(?:\.\d+)?', o_paths[0])[1::2])) - p['width']
        space = gap * (y1 - o_top)
        gw, gh = ggf_scale * (gx1 - gx0), ggf_scale * (gy1 - gy0)
        if ggf == 'beside':                     # on the O's baseline, `gap` after it (negative: the outlines meet)
            tx, ty = x1 + space, y1 - gh
        elif ggf == 'tucked':                   # over the O's lower right, like a badge, its left edge at the O's middle
            tx, ty = p['o'][0] + space, y1 - gh / 2
        else:
            # centred on the picture, not on the O (the user, 2026-11-16): the O and its crest set the width, and the
            # pair is centred on that box below, so the middle of the crest-and-O is the middle of the picture
            tx, ty = (x0 + x1) / 2 - gw / 2, y1 + space
        body += f'<g transform="translate({tx:.1f},{ty:.1f}) scale({ggf_scale}) translate({-gx0:.1f},{-gy0:.1f})">{g_body}</g>'
        lean = 0 if lean is None else lean
    (x0, y0, x1, y1), (xs, ys) = _extent(body)
    # fit the artwork's farthest point from its centre inside the circle, not merely its box inside the square
    if lean is None:
        cx, cy = _smallest_circle(xs, ys)
    else:
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        cx, cy = cx + lean * (p['o'][0] + p['dx'] / 2 - cx), cy + lean * (p['o'][1] + p['dy'] / 2 - cy)
    half = float(np.sqrt((xs - cx) ** 2 + (ys - cy) ** 2).max()) / (1 - 2 * margin)
    back = f'<rect x="{cx - half:.0f}" y="{cy - half:.0f}" width="{2 * half:.0f}" height="{2 * half:.0f}" fill="{background}"/>' if background else ''
    if checker:
        # a faint checker turned 45°, `checks` squares across, in `checker` over the background (the user, 2026-11-17,
        # after trying sunbursts, other patterns and other colours: "yellow with the checker"; the rays at full contrast
        # were "too casino chip mixed with Mr Sparkle", so it is a shade of the background, not a second colour)
        q, n = 2 * half / checks, checks
        squares = ''.join(f'<rect x="{(i - n) * q:.1f}" y="{(j - n) * q:.1f}" width="{q:.1f}" height="{q:.1f}"/>'
                          for i in range(2 * n + 1) for j in range(2 * n + 1) if (i + j) % 2)
        back += f'<g fill="{checker}" transform="translate({cx:.1f},{cy:.1f}) rotate(45)">{squares}</g>'
    if ring:                                    # a band just inside the crop, `ring_width` of the side, drawn over the art
        w = ring_width * 2 * half
        body += f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{half - w / 2:.1f}" fill="none" stroke="{ring}" stroke-width="{w:.1f}"/>'
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{cx - half:.0f} {cy - half:.0f} {2 * half:.0f} {2 * half:.0f}">'
            f'{back}{body}</svg>')


def preview():
    """Clips of the flourish alone: in, one idle loop, out, on the film's ink and then on a sky blue; the same on
    transparency; and the idle loop alone on transparency, which repeats exactly."""
    width, out_at = 1100, SETTLED + 20 + LOOP
    frames = [frame(0, width)] * 24 + [frame(t, width, out_at) for t in range(out_at + OUT_FRAMES)] + [frame(0, width)] * 50
    x, y = (1280 - frames[0].width) // 2, (720 - frames[0].height) // 2
    enc = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '1280x720', '-r', '60', '-i', '-',
                            '-c:v', 'libx264', '-crf', '16', '-pix_fmt', 'yuv420p', '-movflags', '+faststart',
                            f'{OUT}/openggf-flourish-in-idle-out.mp4'], stdin=subprocess.PIPE)
    for back in ((14, 14, 16), (64, 132, 232)):
        for im in frames:
            canvas = Image.new('RGB', (1280, 720), back)
            canvas.paste(im, (x, y), im)
            enc.stdin.write(canvas.tobytes())
    enc.stdin.close()
    enc.wait()
    for name, clip in (('openggf-flourish-in-idle-out-alpha.webm', frames), ('openggf-flourish-idle-loop-alpha.webm', [idle(t, width) for t in range(LOOP)])):
        alpha = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgba', '-s', f'{clip[0].width}x{clip[0].height}',
                                  '-r', '60', '-i', '-', '-c:v', 'libvpx-vp9', '-pix_fmt', 'yuva420p', '-b:v', '0', '-crf', '24',
                                  f'{OUT}/{name}'], stdin=subprocess.PIPE)
        for im in clip:
            alpha.stdin.write(im.tobytes())
        alpha.stdin.close()
        alpha.wait()


def word_share():
    """Where the plain wordmark's box sits inside the flourish's: (left, top, width, height) as fractions."""
    a, b = box(parts(), False), box(parts(), True)
    w, h = b[2] - b[0], b[3] - b[1]
    return (a[0] - b[0]) / w, (a[1] - b[1]) / h, (a[2] - a[0]) / w, (a[3] - a[1]) / h


def main():
    os.makedirs(OUT, exist_ok=True)
    p = parts()
    for old in ('openggf-flourish-preview.mp4', 'openggf-flourish-alpha.webm'):
        if os.path.exists(f'{OUT}/{old}'):
            os.remove(f'{OUT}/{old}')
    open(f'{OUT}/openggf-wordmark.svg', 'w').write(svg(p, plain=True) + '\n')
    open(f'{OUT}/openggf-wordmark-flourish.svg', 'w').write(svg(p) + '\n')
    open(f'{OUT}/openggf-wordmark-flourish-animated.svg', 'w').write(animated_svg() + '\n')
    # the profile picture, in vector and at 1024 square (the largest any profile site asks for); out/art/avatar/
    os.makedirs(f'{ROOT}/out/art/avatar', exist_ok=True)
    for name, back in (('navy', SHADOW), ('yellow', YELLOW), ('ink', '#0e0e10'), ('white', WHITE), ('transparent', None)):
        text = avatar_svg(back)
        open(f'{ROOT}/out/art/avatar/openggf-avatar-{name}.svg', 'w').write(text + '\n')
        render(text, 1024).save(f'{ROOT}/out/art/avatar/openggf-avatar-{name}-1024.png')
    # the chosen one: yellow, a little smaller than the tightest fit, on a faint checker (the user, 2026-11-17)
    text = avatar_svg(YELLOW, margin=0.09, checker='#ffc626')
    open(f'{ROOT}/out/art/avatar/openggf-avatar-yellow-checker.svg', 'w').write(text + '\n')
    render(text, 1024).save(f'{ROOT}/out/art/avatar/openggf-avatar-yellow-checker-1024.png')
    # with GGF under the O (James Johnstone's suggestion); on yellow the GGF stands only on its outline
    for name, back in (('navy', SHADOW), ('yellow', YELLOW), ('ink', '#0e0e10'), ('white', WHITE), ('transparent', None)):
        text = avatar_svg(back, margin=0.07, ggf='below')
        open(f'{ROOT}/out/art/avatar/openggf-avatar-ggf-{name}.svg', 'w').write(text + '\n')
        render(text, 1024).save(f'{ROOT}/out/art/avatar/openggf-avatar-ggf-{name}-1024.png')
    info = p['info']
    print(f'outline {p["width"]:.1f}, shadow offset ({p["dx"]:.0f}, {p["dy"]:.0f}), {len(p["tips"])} quills in one crest, {len(p["tails"])} tails, '
          f'O centre ({p["o"][0]:.1f}, {p["o"][1]:.1f})')
    print(f'letters: {info["before"][0]} curves and {info["before"][1]} corners as traced -> {info["after"][0]} curves and '
          f'{info["after"][1]} lines as drawn; nowhere more than {info["worst"]:.2f} from the concept\'s edge')
    print(f'shared heights {info["heights"]}; round radii {info["radii"]}; ovals {info["ovals"]}')
    print(f'second G is the first moved {info["g_shift"][0]} along (the concept\'s two overlap {info["g_overlap"] * 100:.1f}%); '
          f'{info["wells"]} enclosed gaps filled')
    # check sheet: the wordmark, the flourish settled, and moments of the entry, the idle loop and the exit
    out_at = SETTLED + 60
    stills = [('the wordmark', plain(900)), ('settled', render(svg(p), 1050))]
    stills += [(f'in, frame {t}', frame(t, 1050)) for t in (16, 24, 36, 48)]
    stills += [(f'idle, frame {t}', idle(t, 1050)) for t in (0, 30, 60, 90)]
    stills += [(f'out, frame {t}', frame(out_at + t, 1050, out_at)) for t in (8, 16, 24, 32)]
    sheet = Image.new('RGB', (2 * 1086 + 10, 20 + 7 * 330), (14, 14, 16))
    from PIL import ImageDraw
    d = ImageDraw.Draw(sheet)
    for j, (label, im) in enumerate(stills):
        x, y = 20 + (j % 2) * 1096, 10 + (j // 2) * 330
        sheet.paste(im, (x, y + 16), im)
        d.text((x, y), label, fill=(255, 216, 31))
    sheet.save(f'{OUT}/wordmark-check-2.png')
    preview()
    print(f'{OUT}/: openggf-wordmark.svg, openggf-wordmark-flourish.svg, openggf-wordmark-flourish-animated.svg, '
          'openggf-flourish-in-idle-out.mp4, openggf-flourish-in-idle-out-alpha.webm, openggf-flourish-idle-loop-alpha.webm, wordmark-check-2.png')


if __name__ == '__main__':
    main()
