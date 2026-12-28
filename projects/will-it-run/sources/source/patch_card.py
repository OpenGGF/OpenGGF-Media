"""Second showcase change: the status-bar face on the title card, melting from Doom's to Sonic's."""
p='/home/farrell/scratch/agent-tmp/runtime/task-Mq6nESEW/hs/house_style.py'; s=open(p).read()
def r(a,b,n=1):
    global s
    assert s.count(a)==n,(s.count(a),a); s=s.replace(a,b)
r('''def sweep(old, new, f, t0, dur, edit, direction=None):''','''def card_face(faces, k, t):
    """The game's own status-bar face `faces` = {a, b, box, at, dur}, k output pixels per game pixel, melting a into b."""
    x0, y0, x1, y1 = faces["box"]
    a, b = (np.repeat(np.repeat(np.asarray(Image.open(faces[n]).convert("RGB"), np.float32)[y0:y1, x0:x1], k, 0), k, 1)
            for n in ("a", "b"))
    h, tics = a.shape[0], 46 * clamp((t - faces["at"]) / faces["dur"])
    out, n = b.copy(), math.ceil(a.shape[1] / k)
    lo, hi = melt_offsets(n, int(tics)), melt_offsets(n, int(tics) + 1)
    for i in range(n):
        d = int((lo[i] + (hi[i] - lo[i]) * (tics - int(tics))) * h / 200)
        if d < h:
            out[d:, i * k:(i + 1) * k] = a[:h - d, i * k:(i + 1) * k]
    m = 10
    plate = np.full((h + 2 * m, a.shape[1] + 2 * m, 4), 255, np.float32)
    plate[..., :3] = np.array(YELLOW, np.float32)
    plate[m:-m, m:-m, :3] = out
    return plate


def sweep(old, new, f, t0, dur, edit, direction=None):''')
r('''250 if not v else spec.get("bonus_size_9_16", 230), WHITE)''','''spec.get("bonus_size", 250) if not v else spec.get("bonus_size_9_16", 230), WHITE)''')
r('''        # advent grid: right of the title in 16:9''','''        if faces := self.spec.get("card_faces"):
            u = (t - 14) / 12
            if u > 0:
                im = card_face(faces, 13 if not v else 19, t)
                fx, fy = (1400, 262) if not v else (540 - im.shape[1] / 2, 930)
                paste(c, im, fx + (1 - back(clamp(u), 1.4)) * 1100, fy, clamp(u * 3))
        # advent grid: right of the title in 16:9''')
open(p,'w').write(s)
