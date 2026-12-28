"""Showcase changes to the private house_style.py copy: a title card after a cold open, the Doom screen melt, a
thin divider sweep between two takes, and a viewer's comment drawn inside the picture (so it melts with it)."""
p='/home/farrell/scratch/agent-tmp/runtime/task-Mq6nESEW/hs/house_style.py'; s=open(p).read()
def r(a,b,n=1):
    global s
    assert s.count(a)==n,(s.count(a),a); s=s.replace(a,b)
r('''pk.TRANSITIONS["hwipe"] = house_wipe
''','''pk.TRANSITIONS["hwipe"] = house_wipe


@lru_cache(maxsize=8)
def melt_starts(cols, seed=1993):
    import random
    rnd = random.Random(seed)
    y = [-rnd.randrange(16)]
    for _ in range(cols - 1):
        y.append(max(-15, min(0, y[-1] + rnd.randrange(3) - 1)))
    return y


@lru_cache(maxsize=256)
def melt_offsets(cols, tic):
    """Doom's own screen melt (f_wipe.c): each column waits, then falls faster and faster, in 200ths of the height."""
    out = []
    for y in melt_starts(cols):
        for _ in range(tic):
            y += 1 if y < 0 else (y + 1 if y < 16 else 8) if y < 200 else 0
        out.append(max(0, min(200, y)))
    return np.array(out, np.float32)


def melt(old, new, f, t0, dur, edit, direction=None):
    tics = 46 * (f - t0 + 1) / dur                    # the whole fall in `dur` output frames
    k, u = int(tics), tics - int(tics)
    col = 2 * round(edit.W / 400) if edit.W > edit.H else 12
    cols = math.ceil(edit.W / col)
    fall = (melt_offsets(cols, k) * (1 - u) + melt_offsets(cols, k + 1) * u) * edit.H / 200
    out = new
    for i, d in enumerate(fall):
        d, a, b = int(d), i * col, min(edit.W, (i + 1) * col)
        if d < edit.H:
            out[d:, a:b] = old[:edit.H - d, a:b]
    return out


def sweep(old, new, f, t0, dur, edit, direction=None):
    """One leaning divider passing across: the same moment in two looks."""
    xs, ys, _ = edit.grids()
    reach = LEAN * edit.H / 2 + 20
    edge = -reach + (edit.W + 2 * reach) * smooth((f - t0 + 1) / dur) + LEAN * (edit.H / 2 - ys)
    out = np.where((xs < edge)[..., None], new, old)
    rows = np.abs(new - old).max(axis=(1, 2)) > 2     # only where the two pictures differ
    for lo, hi, c in ((-10, -5, INK), (-5, 5, YELLOW), (5, 10, RED)):
        out[(xs >= edge + lo) & (xs < edge + hi) & rows[:, None]] = np.array(c, np.float32)
    return out


pk.TRANSITIONS["melt"], pk.TRANSITIONS["sweep"] = melt, sweep
MOVES = {"wipe": "hwipe", "melt": "melt", "sweep": "sweep"}


@lru_cache(maxsize=4)
def comment_card(portrait):
    """The viewer's comment as a paper card: a plain avatar, the words as written, and the English under them."""
    k = 1.0 if not portrait else 1.08
    q = lambda v: int(round(v * k))
    a, b = text("Podrá correr doom?", BODY, q(74), INK), text("“Will it run Doom?”", SUB_I, q(44), (92, 102, 140))
    h = text("A COMMENT ON OUR CHANNEL", BODY, q(26), (92, 102, 140))
    w, hh = max(a.shape[1], b.shape[1]) + q(230), q(236)
    out = np.zeros((hh + q(14), w + q(14), 4), np.float32)
    over(out, arr(pk.rounded(w, hh, q(30), INK)), q(14), q(14))
    over(out, arr(pk.rounded(w, hh, q(30), PAPER)), 0, 0)
    d = q(116)
    im = Image.new("RGBA", (d * 4, d * 4), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)
    dr.ellipse((0, 0, d * 4 - 1, d * 4 - 1), fill=(*BLUE, 255))
    mask = Image.new("L", im.size, 0)
    ImageDraw.Draw(mask).ellipse((0, 0, d * 4 - 1, d * 4 - 1), fill=255)
    who = Image.new("RGBA", im.size, (0, 0, 0, 0))
    dw = ImageDraw.Draw(who)
    dw.ellipse((d * 1.3, d * 0.75, d * 2.7, d * 2.15), fill=(*PAPER, 255))
    dw.ellipse((d * 0.7, d * 2.4, d * 3.3, d * 5), fill=(*PAPER, 255))
    im.paste(who, (0, 0), ImageChops.multiply(mask, who.getchannel("A")))
    over(out, arr(im.resize((d, d), Image.LANCZOS)), q(36), (hh - d) // 2)
    x = q(182)
    over(out, h, x, q(24))
    over(out, a, x, q(56))
    over(out, b, x, q(150))
    return out
''')
r('''    k = 0 if spec.get("no_intro") else spec.get("intro_beats", 4)
    segs = []
    for i, seg in enumerate(spec["segment"]):
''','''    after = spec.get("card_after", 0)                 # the title card follows this many cold-open segments
    k = 0 if spec.get("no_intro") or after else spec.get("intro_beats", 4)
    segs, card = [], (0, 0 if spec.get("no_intro") else bf(spec.get("intro_beats", 4)))
    for i, seg in enumerate(spec["segment"]):
        if after and i == after:
            card = (bf(k), bf(k + spec.get("intro_beats", 4)))
            k += spec.get("intro_beats", 4)
''')
r('''(REVEAL if i == 0 else 0)
''','''(REVEAL if i == after else 0)
''')
r('''nxt is not None and nxt.get("transition", "cut") == "wipe" else 0''','''nxt is not None and nxt.get("transition", "cut") in MOVES else 0''')
r('''    intro_end = 0 if spec.get("no_intro") else bf(spec.get("intro_beats", 4))
''','''    intro_end = card[1]
''')
r('''    return dict(beats=beats, segs=segs, intro_end=intro_end, exit_start=bf(end_beat),
                total=total)''','''    return dict(beats=beats, segs=segs, card=card, intro_end=intro_end, exit_start=bf(end_beat),
                total=total)''')
r('''        trans = "hwipe" if seg.get("transition", "cut") == "wipe" else None
''','''        trans = MOVES.get(seg.get("transition", "cut"))
''')
r('''        return c["start"] + d

    def frozen''','''        if self.seg.get("freeze_tail"):              # the last picture holds while the next shot melts in, as Doom's does
            d = min(d, self.f1 - 1 - self.nominal)
        return c["start"] + d

    def frozen''')
r('''        if self.seg.get("time_cut") and''','''        if cm := self.seg.get("comment"):
            card = comment_card(self.geo.fmt == "9x16")
            u = (min(f, self.f1 - 1) - self.nominal - cm.get("from", 8)) / 12
            if u > 0:
                k = 0.4 + 0.6 * back(clamp(u), 1.8)
                im = pk.scaled(card, k) if u < 1 else card
                x, y = cm[f"pos_{self.geo.fmt.replace('x', '_')}"]
                paste(canvas, im, x - im.shape[1] / 2, y - im.shape[0] / 2, clamp(u * 4))
        if self.seg.get("time_cut") and''')
r('''"BONUS") if self.bonus else f"DAY {day}", 250 if not v else 230, WHITE)''','''"BONUS") if self.bonus else f"DAY {day}", 250 if not v else spec.get("bonus_size_9_16", 230), WHITE)''')
r('''T("OPENGGF 0.8 ADVENT CALENDAR", 44''','''T(spec.get("kicker", "OPENGGF 0.8 ADVENT CALENDAR"), 44''')
r('''T("OPENGGF 0.8 ADVENT CALENDAR", 40''','''T(spec.get("kicker", "OPENGGF 0.8 ADVENT CALENDAR"), 40''')
r('''        e.S(Custom(0, segs[0]["f0"] - segs[0]["pre"], lambda f, s, ed: backdrop(ed, f)))
''','''        first = segs[spec.get("card_after", 0)]
        e.S(Custom(p["card"][0], first["f0"] - first["pre"], lambda f, s, ed: backdrop(ed, f)))
''')
r('''(seg.get("wipe_frames", 16) if seg.get("transition") == "wipe" else 0) + seg.get("caption_delay", 6)''','''(seg.get("wipe_frames", 16) if seg.get("transition") in MOVES else 0) + seg.get("caption_delay", 6)''')
r('''IntroCard(0, p["intro_end"], spec, geo)''','''IntroCard(*p["card"], spec, geo)''')
r('''if seg.get("transition") == "wipe" else 0
        fin = min(''','''if seg.get("transition") in ("wipe", "sweep") else 0
        fin = min(''')
r('''    st = spec.get("stingers", {})
    if st.get("intro"):
        e.X(st.get("intro_frame", 2),''','''    st = spec.get("stingers", {})
    for cue in spec.get("cue", []):                   # a named sound at an output frame
        e.X(cue["frame"], str(resolve(spec, cue["path"])), cue.get("gain", 1.0))
    if st.get("intro"):
        e.X(p["card"][0] + st.get("intro_frame", 2),''')
open(p,'w').write(s)
