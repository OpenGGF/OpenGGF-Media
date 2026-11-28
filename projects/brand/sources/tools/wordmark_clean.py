"""wordmark_clean.py: drawn-quality outlines for the wordmark, in place of a raw trace.

A raw trace follows every wobble of the picture it is given and breaks curves into dozens of short pieces. This
redraws each shape the way a person cleaning a logo would:

  - the edge is found below pixel size (the picture is enlarged four times from its soft edge, lightly smoothed,
    and followed there);
  - stretches that are straight become lines, and lines within a few degrees of level or upright are made exactly
    level or upright;
  - level edges meant to share a height (the feet of n and F, the tops of p and n) are put on one line, and all
    level and upright edges sit on half units;
  - where two lines meet, the corner is either sharp, at the exact point where they cross, or a true round tangent
    to both; rounds of about one size across the whole word get one radius;
  - curves are fitted afresh with as few pieces as will stay within a tolerance of the edge, with a point at every
    leftmost, rightmost, top and bottom whose handles are exactly level or upright, and they leave straight edges
    exactly in line;
  - a closed curve that is an oval to within a hair (the O, its counter, the bowl of the p) is replaced by an exact,
    symmetrical one.

A finished contour is a dict: 'pts' is its on-curve points and 'segs' the segment leaving each one, None for a
line or [c1, c2] for a cubic curve to the next point (the last runs back to the first).
"""
import copy
import math

import numpy as np
import potrace
from PIL import Image
from scipy import ndimage

STEP = 0.5                  # spacing of the points an edge is followed with, in units of the picture
K = 0.5522847498            # how far a quarter-circle's handles reach along its tangents


# ---------------------------------------------------------------- the edge, as closely spaced points

def supersample(alpha, scale=4, blur=1.6):
    """A soft picture (0..1) as a hard mask `scale` times larger, its edge where the soft one crosses a half."""
    h, w = alpha.shape
    big = np.asarray(Image.fromarray(alpha.astype(np.float32), 'F').resize((w * scale, h * scale), Image.BICUBIC))
    return ndimage.gaussian_filter(big, blur) > 0.5


def edges(mask, scale=1.0, ox=0.0, oy=0.0, turd=200):
    """The closed edges of a mask (True inside) as arrays of points STEP apart, in the picture's own units."""
    out = []
    for curve in potrace.Bitmap(~mask).trace(turdsize=turd, alphamax=1.0, opticurve=False):
        pts, cur = [], np.array([curve.start_point.x, curve.start_point.y])
        for seg in curve.segments:
            end = np.array([seg.end_point.x, seg.end_point.y])
            if seg.is_corner:
                mid = np.array([seg.c.x, seg.c.y])
                for a, b in ((cur, mid), (mid, end)):
                    n = max(1, int(np.hypot(*(b - a))))
                    pts += [a + (b - a) * k / n for k in range(n)]
            else:
                c1, c2 = np.array([seg.c1.x, seg.c1.y]), np.array([seg.c2.x, seg.c2.y])
                n = max(2, int(np.hypot(*(c1 - cur)) + np.hypot(*(c2 - c1)) + np.hypot(*(end - c2))))
                t = (np.arange(n) / n)[:, None]
                pts += list((1 - t) ** 3 * cur + 3 * (1 - t) ** 2 * t * c1 + 3 * (1 - t) * t * t * c2 + t ** 3 * end)
            cur = end
        p = np.array(pts) / scale + (ox, oy)
        closed = np.vstack([p, p[:1]])
        along = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(closed, axis=0).T))])
        n = max(8, int(round(along[-1] / STEP)))
        at = np.arange(n) * along[-1] / n
        out.append(np.column_stack([np.interp(at, along, closed[:, 0]), np.interp(at, along, closed[:, 1])]))
    return out


def unit(v):
    n = math.hypot(v[0], v[1])
    return np.array([v[0] / n, v[1] / n]) if n > 1e-12 else np.array([1.0, 0.0])


def turning(P, reach, closed=True):
    """The angle the edge turns through at each point, looking `reach` units either way (degrees)."""
    w = max(1, int(round(reach / STEP)))
    if closed:
        back, ahead = P - np.roll(P, w, 0), np.roll(P, -w, 0) - P
    else:
        idx = np.arange(len(P))
        back, ahead = P - P[np.maximum(idx - w, 0)], P[np.minimum(idx + w, len(P) - 1)] - P
    cross = back[:, 0] * ahead[:, 1] - back[:, 1] * ahead[:, 0]
    dot = (back * ahead).sum(1)
    return np.degrees(np.abs(np.arctan2(cross, dot)))


# ---------------------------------------------------------------- straight stretches

def straight_runs(P, least=14.0, near=0.15):
    """Stretches of a closed edge that are straight: (first index, last index) into P rolled so that it starts at
    its sharpest turn, and that rolled P.
    A stretch is first taken as far as no point strays from its chord by more than a whisker plus 0.6% of its
    length, and its two ends are then set where the edge leaves the line through its middle by `near`, the same
    way at both ends. A flat piece of a large round passes that too, so a stretch counts as straight only if it
    is either long and does not bow (its middle within 0.3% of its length of its chord), or short and the edge
    turns away smartly at both its ends, as it does into a corner and does not along a round."""
    n = len(P)
    P = np.roll(P, -int(np.argmax(turning(P, 3.0))), 0)
    PP = np.vstack([P, P, P])                                   # the middle copy is the edge; its neighbours let a run look past either end

    def ok(i, j):
        a, b = PP[i], PP[j]
        length = math.hypot(b[0] - a[0], b[1] - a[1])
        if length < 1e-9:
            return False
        d = np.abs((PP[i:j + 1, 0] - a[0]) * (b[1] - a[1]) - (PP[i:j + 1, 1] - a[1]) * (b[0] - a[0])) / length
        return float(d.max()) < 0.05 + 0.006 * length

    runs, i, need = [], n, int(least / STEP)
    while i < 2 * n - need:
        if not ok(i, i + need):
            i += 2
            continue
        good, step, limit = i + need, need, i + n - 2
        while good + step <= limit and ok(i, good + step):
            good += step
            step *= 2
        while step > 1:                                         # then creep up on the last point that still passes
            step //= 2
            if good + step <= limit and ok(i, good + step):
                good += step
        c, d = fit_line(PP[i:good + 1])
        away = np.abs((PP[:, 0] - c[0]) * d[1] - (PP[:, 1] - c[1]) * d[0])
        first, last = (i + good) // 2, (i + good) // 2
        floor = runs[-1][1] if runs else n - int(8 / STEP)
        while first > floor and away[first - 1] < near:
            first -= 1
        while last < first + n - 2 and away[last + 1] < near:
            last += 1
        length, out = (last - first) * STEP, int(4 / STEP)
        trim = (last - first) // 7
        core = PP[first + trim: last - trim + 1]
        a, b = core[0], core[-1]
        span = math.hypot(b[0] - a[0], b[1] - a[1]) or 1e-9
        signed = ((core[:, 0] - a[0]) * (b[1] - a[1]) - (core[:, 1] - a[1]) * (b[0] - a[0])) / span
        flat = abs(float(signed[len(core) // 3: 2 * len(core) // 3].mean())) < 0.02 + 0.003 * span
        cornered = away[first - out] >= 1.0 and away[last + out] >= 1.0
        if length >= least * 0.8 and ((length >= 40 and flat) or (length < 40 and cornered)):
            runs.append((first, last))
            i = max(last, i + 2)
        else:
            i += 2
    runs = [(i - n, j - n) for i, j in runs]
    if runs and runs[-1][1] - n > runs[0][0]:                   # the last run may not run on into the first
        runs[-1] = (runs[-1][0], runs[0][0] + n)
    return runs, P


def fit_line(Q):
    """The line through a run of points: a point on it and its direction (the way the points run)."""
    core = Q[len(Q) // 7: len(Q) - len(Q) // 7] if len(Q) > 12 else Q
    c = core.mean(0)
    _, _, vt = np.linalg.svd(core - c)
    d = vt[0] if np.dot(vt[0], Q[-1] - Q[0]) > 0 else -vt[0]
    return c, unit(d)


def snap_line(line, degrees=2.5):
    """A line within a few degrees of level or upright is made exactly so."""
    d, lean = line['d'], math.sin(math.radians(degrees))
    if abs(d[1]) < lean:
        line['d'], line['axis'] = np.array([1.0 if d[0] > 0 else -1.0, 0.0]), 'H'
    elif abs(d[0]) < lean:
        line['d'], line['axis'] = np.array([0.0, 1.0 if d[1] > 0 else -1.0]), 'V'


def cross_point(a, b):
    """Where two lines cross, or None if they run nearly the same way."""
    den = a['d'][0] * b['d'][1] - a['d'][1] * b['d'][0]
    if abs(den) < math.sin(math.radians(10)):
        return None
    t = ((b['c'][0] - a['c'][0]) * b['d'][1] - (b['c'][1] - a['c'][1]) * b['d'][0]) / den
    return a['c'] + a['d'] * t


def foot(p, line):
    """The point of a line nearest to p."""
    return line['c'] + line['d'] * float(np.dot(p - line['c'], line['d']))


# ---------------------------------------------------------------- fitting curves (after Schneider, Graphics Gems)

def bezier(b, u):
    u = np.asarray(u)[:, None]
    return (1 - u) ** 3 * b[0] + 3 * (1 - u) ** 2 * u * b[1] + 3 * (1 - u) * u * u * b[2] + u ** 3 * b[3]


def one_cubic(Q, u, t1, t2):
    p0, p3 = Q[0], Q[-1]
    b1, b2 = (3 * u * (1 - u) ** 2)[:, None], (3 * u * u * (1 - u))[:, None]
    a1, a2 = t1[None, :] * b1, t2[None, :] * b2
    c00, c01, c11 = (a1 * a1).sum(), (a1 * a2).sum(), (a2 * a2).sum()
    rest = Q - (p0 * ((1 - u) ** 3)[:, None] + p0 * b1 + p3 * b2 + p3 * (u ** 3)[:, None])
    x0, x1 = (a1 * rest).sum(), (a2 * rest).sum()
    det = c00 * c11 - c01 * c01
    span = math.hypot(*(p3 - p0))
    l1, l2 = ((x0 * c11 - x1 * c01) / det, (c00 * x1 - c01 * x0) / det) if abs(det) > 1e-12 else (0.0, 0.0)
    if l1 < 1e-6 * span or l2 < 1e-6 * span:
        l1 = l2 = span / 3
    return [p0, p0 + t1 * l1, p3 + t2 * l2, p3]


def fit(Q, t1, t2, tol):
    """Cubic curves through the points Q, leaving along t1 and arriving against t2, within tol of them."""
    Q = np.asarray(Q, float)
    if len(Q) < 3 or math.hypot(*(Q[-1] - Q[0])) < 1e-6:
        span = math.hypot(*(Q[-1] - Q[0])) / 3
        return [[Q[0], Q[0] + t1 * span, Q[-1] + t2 * span, Q[-1]]]
    along = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(Q, axis=0).T))])
    u = along / along[-1]
    b = one_cubic(Q, u, t1, t2)
    miss = np.hypot(*(bezier(b, u) - Q).T)
    for _ in range(12):
        if miss.max() < tol:
            return [b]
        if miss.max() > tol * 6:
            break
        d = bezier(b, u) - Q                                    # move each point's place along the curve nearer to it
        uu = u[:, None]
        d1 = 3 * ((1 - uu) ** 2 * (b[1] - b[0]) + 2 * (1 - uu) * uu * (b[2] - b[1]) + uu ** 2 * (b[3] - b[2]))
        d2 = 6 * ((1 - uu) * (b[2] - 2 * b[1] + b[0]) + uu * (b[3] - 2 * b[2] + b[1]))
        den = (d1 * d1).sum(1) + (d * d2).sum(1)
        u = np.clip(u - np.where(np.abs(den) > 1e-12, (d * d1).sum(1) / np.where(den == 0, 1, den), 0), 0, 1)
        b = one_cubic(Q, u, t1, t2)
        miss = np.hypot(*(bezier(b, u) - Q).T)
    if miss.max() < tol:
        return [b]
    k = int(np.clip(np.argmax(miss), 2, len(Q) - 3)) if len(Q) > 5 else len(Q) // 2
    w = min(4, k, len(Q) - 1 - k)
    mid = unit(Q[k - w] - Q[k + w]) if w else unit(Q[k - 1] - Q[k + 1])
    return fit(Q[:k + 1], t1, mid, tol) + fit(Q[k:], -mid, t2, tol)


def nodes(Q, sharp=38.0, keep=6.0):
    """Where a stretch of curve needs a point: sharp turns, and the leftmost, rightmost, top and bottom of smooth
    parts. Returns (index, tangent arriving, tangent leaving) with each tangent pointing along the direction of
    travel; a sharp turn has different ones either side."""
    m = len(Q)
    out, taken = [], []
    turn = turning(Q, 2.5, closed=False)
    w, edge = int(2.5 / STEP), int(3.0 / STEP)
    for i in range(edge, m - edge):
        if turn[i] > sharp and turn[i] == turn[max(0, i - w): i + w + 1].max() and all(abs(i - t) > w for t in taken):
            out.append((i, unit(Q[i] - Q[i - edge]), unit(Q[i + edge] - Q[i])))
            taken.append(i)
    w3, keep = int(1.5 / STEP), int(keep / STEP)
    T = Q[2 * w3:] - Q[:-2 * w3]                                # direction of travel at points w3 .. m-w3-1
    for coord, tangent in ((0, lambda s: np.array([0.0, s])), (1, lambda s: np.array([s, 0.0]))):
        flips = np.flatnonzero(np.sign(T[1:, coord]) * np.sign(T[:-1, coord]) < 0) + w3 + 1
        for i in flips:
            i = int(i)
            if keep <= i < m - keep and all(abs(i - t) > keep for t in taken):
                way = tangent(1.0 if T[i - w3, 1 - coord] > 0 else -1.0)
                out.append((i, way, way))
                taken.append(i)
    return sorted(out, key=lambda v: v[0])


def curve_through(Q, t_in, t_out, tol, sharp=38.0, keep=6.0):
    """Curves through the points Q: t_in is the direction of travel at its start, t_out at its end."""
    marks = nodes(Q, sharp, keep)
    cuts = [(0, None, t_in)] + marks + [(len(Q) - 1, t_out, None)]
    out = []
    for (i, _, leave), (j, arrive, _) in zip(cuts, cuts[1:]):
        out += fit(Q[i:j + 1], leave, -arrive, tol)
    return out


# ---------------------------------------------------------------- one shape, drafted

def draft(P, tol=0.6, straight=True, sharp=38.0, keep=6.0):
    """A closed edge as lines and the stretches between them, before anything is shared across shapes.
    Returns {'lines': [...], 'gaps': [...]}, or with no lines {'loop': points}. `sharp` is the turn (degrees over five
    units) that makes a corner, `keep` the least distance between two points on a curve."""
    runs, P = straight_runs(P) if straight else ([], P)
    if not runs:
        return {'loop': P, 'tol': tol, 'sharp': sharp, 'keep': keep}
    n, lines, gaps = len(P), [], []
    PP = np.vstack([P, P, P])
    for k, (i, j) in enumerate(runs):
        c, d = fit_line(PP[n + i:n + j + 1])
        line = {'c': c, 'd': d, 'axis': None, 'len': (j - i) * STEP}
        snap_line(line)
        lines.append(line)
        nxt = runs[k + 1][0] if k + 1 < len(runs) else runs[0][0] + n
        gaps.append(PP[n + j:n + max(nxt, j) + 1])
    return {'lines': lines, 'gaps': gaps, 'tol': tol, 'sharp': sharp, 'keep': keep}


def share_heights(drafts, gap=2.5, least=15.0):
    """Level lines within `gap` of each other across all the shapes share one height; level and upright lines all
    sit on half units. Returns the heights that more than one long line shares."""
    level = []
    for dr in drafts:
        for line in dr.get('lines', []):
            if line['axis'] == 'V':
                line['c'] = np.array([round(line['c'][0] * 2) / 2, line['c'][1]])
            elif line['axis'] == 'H':
                level.append(line)
    level.sort(key=lambda v: v['c'][1])
    groups, shared = [], []
    for line in level:
        if groups and line['c'][1] - groups[-1][-1]['c'][1] <= gap:
            groups[-1].append(line)
        else:
            groups.append([line])
    for g in groups:
        long = [v for v in g if v['len'] >= least] or g
        y = round(sum(v['c'][1] * v['len'] for v in long) / sum(v['len'] for v in long) * 2) / 2
        if len(long) > 1:
            shared.append((y, len(long)))
        for line in g:
            line['c'] = np.array([line['c'][0], y])
    return shared


def join(a, b, Q):
    """How line a runs into line b across the points Q between them: a sharp corner, a round, or a free curve."""
    if a is b:
        return {'kind': 'free'}
    corner = cross_point(a, b)
    if corner is None:
        return {'kind': 'free'}
    d1 = float(np.dot(corner - foot(Q[0], a), a['d']))
    d2 = float(np.dot(foot(Q[-1], b) - corner, b['d']))
    phi = math.acos(float(np.clip(np.dot(a['d'], b['d']), -1, 1)))            # how far the edge turns here
    if abs(d1) < 2.6 and abs(d2) < 2.6:
        return {'kind': 'sharp', 'corner': corner}
    if 0 < d1 <= 34 and 0 < d2 <= 34 and 0.5 < d1 / d2 < 2 and math.radians(25) < phi < math.radians(155) \
            and (d1 + d2) / 2 / math.tan(phi / 2) <= 40:
        d = (d1 + d2) / 2
        d += math.sqrt(0.3 * d)                                 # a line is followed until the edge is 0.15 off it, a little into the round
        if d / math.tan(phi / 2) < 5.5:                         # too small to be meant as a round: a corner
            return {'kind': 'sharp', 'corner': corner}
        if a['axis'] and b['axis'] and max(d1, d2) <= 22:       # a small corner between a level and an upright edge
            return {'kind': 'round', 'corner': corner, 'phi': phi, 'r': d / math.tan(phi / 2)}
        arc = bezier(round_arc(corner, a['d'], b['d'], d, phi), np.linspace(0, 1, 40))
        miss = max(float(np.hypot(*(arc - q).T).min()) for q in Q[::2])
        if miss < 1.3:
            return {'kind': 'round', 'corner': corner, 'phi': phi, 'r': d / math.tan(phi / 2)}
    return {'kind': 'free'}


def round_arc(corner, da, db, d, phi):
    """A circular round tangent to two lines, starting d before their crossing and ending d after it."""
    p0, p3 = corner - da * d, corner + db * d
    h = d * (4 / 3) * math.tan(phi / 4) / math.tan(phi / 2)
    return [p0, p0 + da * h, p3 - db * h, p3]


def share_radii(drafts, same=1.6):
    """Rounds of about one size (within `same` of each other) across all the shapes get one radius. Returns the
    radii in use and how many corners have each."""
    found = sorted((j for dr in drafts for j in dr.get('joins', []) if j['kind'] == 'round'), key=lambda j: j['r'])
    groups = []
    for j in found:
        if groups and j['r'] <= groups[-1][0]['r'] * same:
            groups[-1].append(j)
        else:
            groups.append([j])
    used = []
    for g in groups:
        r = round(sorted(j['r'] for j in g)[len(g) // 2] * 2) / 2
        used.append((r, len(g)))
        for j in g:
            j['r'] = r
    return used


def plan_joins(dr):
    lines, gaps = dr['lines'], dr['gaps']
    dr['joins'] = [join(lines[k], lines[(k + 1) % len(lines)], gaps[k]) for k in range(len(lines))]


def finish(dr):
    """The drafted shape as a finished contour."""
    tol, sharp, keep = dr['tol'], dr['sharp'], dr['keep']
    if 'loop' in dr:
        P = dr['loop']
        turn = turning(P, 2.5)
        if turn.max() > sharp:                                  # start at the sharpest corner, with its own two directions
            P = np.roll(P, -int(np.argmax(turn)), 0)
            Q, e = np.vstack([P, P[:1]]), int(3.0 / STEP)
            leave, arrive = unit(Q[e] - Q[0]), unit(Q[-1] - Q[-1 - e])
        else:                                                   # or at the leftmost point, where travel is upright
            P = np.roll(P, -int(np.argmin(P[:, 0])), 0)
            Q = np.vstack([P, P[:1]])
            leave = arrive = np.array([0.0, 1.0 if Q[3][1] > Q[0][1] else -1.0])
        curves = curve_through(Q, leave, arrive, tol, sharp, keep)
        return {'pts': [list(b[0]) for b in curves], 'segs': [[list(b[1]), list(b[2])] for b in curves]}
    lines, gaps, joins = dr['lines'], dr['gaps'], dr['joins']
    n, pieces = len(lines), []
    for k in range(n):
        a, b, j, Q = lines[k], lines[(k + 1) % n], joins[k], np.array(gaps[k], float)
        if j['kind'] == 'sharp':
            pieces.append((j['corner'], [], j['corner']))
        elif j['kind'] == 'round':
            room = min(a['len'], b['len']) * 0.9 + 4            # a round may not be longer than the edges it joins
            arc = round_arc(j['corner'], a['d'], b['d'], min(j['r'] * math.tan(j['phi'] / 2), room), j['phi'])
            pieces.append((arc[0], [arc], arc[3]))
        else:
            Q[0], Q[-1] = foot(Q[0], a), foot(Q[-1], b)
            m = min(len(Q) - 1, int(3.0 / STEP))
            leave = a['d'] if np.dot(unit(Q[m] - Q[0]), a['d']) > math.cos(math.radians(30)) else unit(Q[m] - Q[0])
            arrive = b['d'] if np.dot(unit(Q[-1] - Q[-1 - m]), b['d']) > math.cos(math.radians(30)) else unit(Q[-1] - Q[-1 - m])
            pieces.append((Q[0], curve_through(Q, leave, arrive, tol, sharp, keep), Q[-1]))
    pts, segs = [], []
    for k in range(n):
        start, (end, curves, _) = pieces[k - 1][2], pieces[k]
        if math.hypot(*(end - start)) > 1e-6:
            pts.append(list(start))
            segs.append(None)
        for b in curves:
            pts.append(list(b[0]))
            segs.append([list(b[1]), list(b[2])])
    return {'pts': pts, 'segs': segs}


# ---------------------------------------------------------------- finishing touches on contours

def off_line(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    length = math.hypot(dx, dy) or 1e-9
    return abs((p[0] - a[0]) * dy - (p[1] - a[1]) * dx) / length, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / length ** 2


def straighten(c, slack=0.006, least=10.0):
    """A fitted curve that strays from its chord by less than `slack` of its length is a line; two lines in a row
    that are one line become one."""
    n = len(c['pts'])
    for i in range(n):
        s = c['segs'][i]
        if s is not None:
            a, b = c['pts'][i], c['pts'][(i + 1) % n]
            (d1, t1), (d2, t2) = off_line(s[0], a, b), off_line(s[1], a, b)
            length = math.hypot(b[0] - a[0], b[1] - a[1])
            if length >= least and 0.75 * max(d1, d2) < slack * length and -0.05 < min(t1, t2) and max(t1, t2) < 1.05:
                c['segs'][i] = None
    again = True
    while again and len(c['pts']) > 3:
        again = False
        n = len(c['pts'])
        for i in range(n):
            a, b, d = c['pts'][(i - 1) % n], c['pts'][i], c['pts'][(i + 1) % n]
            if c['segs'][(i - 1) % n] is None and c['segs'][i] is None:
                off, t = off_line(b, a, d)
                if (off < 0.08 and 0 < t < 1) or math.hypot(b[0] - a[0], b[1] - a[1]) < 0.05:
                    del c['pts'][i], c['segs'][i]
                    again = True
                    break
    return c


def collapse(c, eps=0.3, least=8.0):
    """Several pieces in a row that together are one straight line (every point and handle within eps of it)
    become that line."""
    again = True
    while again:
        again = False
        n = len(c['pts'])
        for i in range(n):
            best = 0
            for run in range(2, min(n - 1, 6) + 1):
                a, b = c['pts'][i], c['pts'][(i + run) % n]
                if math.hypot(b[0] - a[0], b[1] - a[1]) < least:
                    continue
                inside = [c['pts'][(i + k) % n] for k in range(1, run)]
                inside += [h for k in range(run) if c['segs'][(i + k) % n] is not None for h in c['segs'][(i + k) % n]]
                if all(off_line(q, a, b)[0] < eps and -0.02 < off_line(q, a, b)[1] < 1.02 for q in inside):
                    best = run
            if best:
                for _ in range(best - 1):
                    k = (next(j for j, q in enumerate(c['pts']) if q is c['pts'][i]) + 1) % len(c['pts'])
                    i_obj = c['pts'][i] if k > i else c['pts'][i - 1] if False else c['pts'][i]
                    del c['pts'][k], c['segs'][k]
                    i = next(j for j, q in enumerate(c['pts']) if q is i_obj)
                c['segs'][i] = None
                again = True
                break
    return c


def point_on(c, i, t):
    n = len(c['pts'])
    p0, p3, s = c['pts'][i], c['pts'][(i + 1) % n], c['segs'][i]
    if s is None:
        return p0[0] + (p3[0] - p0[0]) * t, p0[1] + (p3[1] - p0[1]) * t
    u = 1 - t
    return tuple(u ** 3 * p0[k] + 3 * u * u * t * s[0][k] + 3 * u * t * t * s[1][k] + t ** 3 * p3[k] for k in (0, 1))


def sample(c, per=24):
    return np.array([point_on(c, i, j / per) for i in range(len(c['pts'])) for j in range(per)])


def area(c):
    p = sample(c, 8)
    q = np.roll(p, -1, 0)
    return float((p[:, 0] * q[:, 1] - q[:, 0] * p[:, 1]).sum() / 2)


def oval(cx, cy, rx, ry, k, clockwise):
    """A symmetrical closed curve of four pieces; k = 0.5523 makes it an ellipse and more makes it squarer."""
    quarter = [(1, 0), (0, 1), (-1, 0), (0, -1)] if clockwise else [(1, 0), (0, -1), (-1, 0), (0, 1)]
    pts, segs = [], []
    for (ax, ay), (bx, by) in zip(quarter, quarter[1:] + quarter[:1]):
        pts.append([cx + ax * rx, cy + ay * ry])
        segs.append([[cx + (ax + bx * k) * rx, cy + (ay + by * k) * ry], [cx + (bx + ax * k) * rx, cy + (by + ay * k) * ry]])
    return {'pts': pts, 'segs': segs}


def fine(c, spacing=0.15):
    """Points along the contour no more than `spacing` apart."""
    n, out = len(c['pts']), []
    for i in range(n):
        a, b, s = c['pts'][i], c['pts'][(i + 1) % n], c['segs'][i]
        hull = [a, b] if s is None else [a, s[0], s[1], b]
        length = sum(math.hypot(q[0] - p[0], q[1] - p[1]) for p, q in zip(hull, hull[1:]))
        k = max(2, int(length / spacing))
        out += [point_on(c, i, j / k) for j in range(k)]
    return np.array(out)


def miss(c, P):
    """How far the points P lie from contour c at worst, and on average."""
    from scipy.spatial import cKDTree
    d, _ = cKDTree(fine(c)).query(P)
    return float(d.max()), float(d.mean())


def as_oval(c, P, limit=0.008):
    """The contour as an exact symmetrical oval, if its edge P is one to within `limit` of its size (and at least
    one unit); else None. Returns the oval and (cx, cy, rx, ry, squareness, worst miss)."""
    if any(s is None for s in c['segs']):
        return None
    (x0, y0), (x1, y1) = P.min(0), P.max(0)
    cx, cy, rx, ry = round(x0 + x1) / 2, round(y0 + y1) / 2, round(x1 - x0) / 2, round(y1 - y0) / 2
    tried = [(miss(oval(cx, cy, rx, ry, k, area(c) > 0), P)[0], k) for k in [K] + list(np.arange(0.52, 0.66, 0.005))]
    best = min(tried, key=lambda v: v[0])
    if tried[0][0] <= best[0] + 0.25:                           # a true ellipse, if it is as good as any
        best = tried[0]
    if best[0] >= max(1.0, limit * 2 * max(rx, ry)):
        return None
    return oval(cx, cy, rx, ry, round(float(best[1]), 3), area(c) > 0), (cx, cy, rx, ry, round(float(best[1]), 3), round(best[0], 2))


def shifted(contours, dx, dy):
    out = copy.deepcopy(contours)
    for c in out:
        for p in c['pts']:
            p[0] += dx
            p[1] += dy
        for s in c['segs']:
            if s is not None:
                for h in s:
                    h[0] += dx
                    h[1] += dy
    return out


def scaled(contours, k, dx=0.0, dy=0.0):
    out = copy.deepcopy(contours)
    for c in out:
        for p in c['pts'] + [h for s in c['segs'] if s is not None for h in s]:
            p[0], p[1] = p[0] * k + dx, p[1] * k + dy
    return out


def number(v):
    return f'{v:.2f}'.rstrip('0').rstrip('.')


def to_path(contours):
    d = []
    for c in contours:
        n = len(c['pts'])
        d.append(f'M{number(c["pts"][0][0])},{number(c["pts"][0][1])}')
        for i in range(n):
            p, s = c['pts'][(i + 1) % n], c['segs'][i]
            if s is None:
                if i < n - 1:                                   # the closing line is the Z
                    d.append(f'L{number(p[0])},{number(p[1])}')
            else:
                d.append(f'C{number(s[0][0])},{number(s[0][1])} {number(s[1][0])},{number(s[1][1])} {number(p[0])},{number(p[1])}')
        d.append('Z')
    return ''.join(d)


def count(contours):
    """(contours, curves, lines, lines that are exactly level or upright)"""
    curves = sum(1 for c in contours for s in c['segs'] if s is not None)
    lines = sum(1 for c in contours for s in c['segs'] if s is None)
    true = 0
    for c in contours:
        n = len(c['pts'])
        for i in range(n):
            a, b = c['pts'][i], c['pts'][(i + 1) % n]
            if c['segs'][i] is None and (abs(a[0] - b[0]) < 1e-6 or abs(a[1] - b[1]) < 1e-6):
                true += 1
    return len(contours), curves, lines, true


def shapes(alpha, straight=True, tol=0.6, blur=1.6, pad=8, sharp=38.0, keep=6.0):
    """The drafts of every closed edge in a soft picture (0..1), following only the part of it that is not empty."""
    ys, xs = np.nonzero(alpha > 0.02)
    x0, y0 = max(0, xs.min() - pad), max(0, ys.min() - pad)
    crop = alpha[y0:ys.max() + pad + 1, x0:xs.max() + pad + 1]
    found = [(P, draft(P, tol, straight, sharp, keep)) for P in edges(supersample(crop, 4, blur), 4, x0, y0)]
    return [d for _, d in found], [P for P, _ in found]


def drawn(drafts, sources, ovals=True):
    """Finish drafts (after anything shared across them has been settled). Returns the contours and, for each, how
    far its source edge lies from it at worst and on average, and its oval if it became one."""
    out, notes = [], []
    for dr, P in zip(drafts, sources):
        c = collapse(straighten(finish(dr)))
        fit_oval = as_oval(c, P) if ovals else None
        if fit_oval:
            c = fit_oval[0]
        out.append(c)
        notes.append({'miss': miss(c, P), 'oval': fit_oval[1] if fit_oval else None})
    return out, notes
