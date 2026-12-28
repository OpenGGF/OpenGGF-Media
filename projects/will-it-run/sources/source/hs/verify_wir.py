"""Will It Run? delivery checks for ONE master: verify_wir.py SPEC FMT MP4 OUT.json
Decode (ffmpeg -xerror), geometry, integrated loudness and true peak on the AAC, whole-frame flashes (opposing luma
transitions of >= 20/255; the 3 Hz rule allows 3 in a second), red flashes (saturated-red area jumps), and cadence: each
gameplay frame is matched against its take's PNGs (median abs difference, so captions don't matter) and must be the
expected source frame. Adapted from Door 22's verify_d22r4.py."""
import json, re, subprocess, sys
from pathlib import Path
import numpy as np
from PIL import Image
sys.path.insert(0, str(Path(__file__).parent))
import house_style as hs
spec_path, fmt, vid, out = sys.argv[1:5]
spec, p = hs.prepare(spec_path)
W, H = (1920, 1080) if fmt == "16x9" else (1080, 1920)
run = lambda c: subprocess.run(c, capture_output=True, text=True)
dec = subprocess.Popen(["ffmpeg", "-v", "error", "-xerror", "-i", vid, "-map", "0:a", "-f", "null", "-"], stderr=subprocess.PIPE, text=True)
ebu = subprocess.Popen(["ffmpeg", "-hide_banner", "-nostats", "-i", vid, "-map", "0:a", "-af", "ebur128=peak=true", "-f", "null", "-"], stderr=subprocess.PIPE, text=True)
r = dict(file=vid, probe=json.loads(run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_name,codec_type,width,height,pix_fmt,r_frame_rate,nb_frames,sample_rate,channels", "-show_entries", "format=duration,size", "-of", "json", vid]).stdout))
# source rectangle checked, and where it lands in the output
def src(c):
    if fmt == "16x9": return (90, 40, 310, 150)
    x0, _, x1, _ = c["win_v"][0]
    return (int(x0) + 8, 40, int(x1) - 8, 150)
segs = []
for s in p["segs"]:
    c = s["seg"]["clip"][0]
    segs.append((s["f0"], s["f1"], dict(c, framed=s["seg"]["kind"] == "framed")))
def box(c):
    SRC = src(c)
    k, ox, oy = (4.0, 160, 184) if c["framed"] else (4.8, 0.0, 540 - 112 * 4.8)
    if fmt == "16x9": return [round(v) for v in (SRC[0] * k + ox, SRC[1] * k + oy, SRC[2] * k + ox, SRC[3] * k + oy)]
    x0, y0, x1, _ = c["win_v"][0]; z = 1080 / (x1 - x0)
    return [round(v) for v in ((SRC[0] - x0) * z, c["win_y"] + (SRC[1] - y0) * z, (SRC[2] - x0) * z, c["win_y"] + (SRC[3] - y0) * z)]
cache = {}
def ref(name, n, rect):
    if (name, n, rect) not in cache:
        f = Path(hs.resolve(spec, spec["sources"][name]["frames"])) / f"{n:05d}.png"
        cache[name, n, rect] = np.asarray(Image.open(f).convert("RGB").crop(rect).resize((110, 55), Image.BOX), np.int16) if f.exists() else None
        if len(cache) > 60: cache.pop(next(iter(cache)))
    return cache[name, n, rect]
pr = subprocess.Popen(["ffmpeg", "-v", "error", "-xerror", "-threads", "3", "-i", vid, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
lum, red, bad, seen, f = [], [], [], {}, 0
while True:
    b = pr.stdout.read(W * H * 3)
    if len(b) < W * H * 3: break
    a = np.frombuffer(b, np.uint8).reshape(H, W, 3); s8 = a[::8, ::8].astype(np.float32)
    lum.append(float((s8 @ np.array([0.2126, 0.7152, 0.0722], np.float32)).mean()))
    red.append(float((s8[..., 0] > 0.8 * s8.sum(2).clip(1)).mean()))
    q = next((s for s in segs if s[0] + 30 <= f < s[1] - 4), None)
    if q:
        c = q[2]; x0, y0, x1, y1 = box(c); g = np.asarray(Image.fromarray(a[y0:y1, x0:x1]).resize((110, 55), Image.BOX), np.int16)
        exp = c["start"] + f - q[0]; er = {}
        for d in (0, -1, 1, -2, 2):
            m = ref(c["source"], exp + d, src(c))
            if m is not None: er[d] = float(np.mean(np.minimum(np.abs(g - m).mean(2), 24)))
        key = f'{c["source"]}@{c["start"]}'; seen[key] = seen.get(key, 0) + 1
        if 0 not in er or er[0] > min(er.values()) + 0.6: bad.append((f, key, {k_: round(v, 2) for k_, v in er.items()}))
    f += 1
pr.wait(); err = pr.stderr.read().decode(); dl = np.diff(lum); lum = np.array(lum)
tr = [(i, np.sign(v)) for i, v in enumerate(dl) if abs(v) >= 20]
fl = [i1 for (i1, s1), (i2, s2) in zip(tr, tr[1:]) if s1 != s2 and i2 - i1 <= 30]
dr = np.diff(red); rt = [i for i, v in enumerate(dr) if abs(v) >= 0.25]
worst = lambda v: max([sum(1 for x in v if s <= x < s + 60) for s in v] or [0])
e = ebu.communicate()[1]; de = dec.communicate()[1]
r.update(decode_ok=not err.strip() and not de.strip() and pr.returncode == 0, frames=f, lufs_i=float(re.findall(r"I:\s+(-?[\d.]+) LUFS", e)[-1]), true_peak=float(re.findall(r"Peak:\s+(-?[\d.]+) dBFS", e)[-1]),
         flash=dict(transitions=[int(i) for i, _ in tr], pairs=len(fl), worst_per_second=worst(fl), red_jumps=rt, red_worst_per_second=worst(rt), max_dluma=round(float(np.abs(dl).max()), 1)),
         cadence=dict(checked=seen, off=len(bad), first_off=bad[:12]))
Path(out).write_text(json.dumps(r, indent=1))
print(fmt, "decode", r["decode_ok"], "frames", f, "LUFS", r["lufs_i"], "TP", r["true_peak"], "flash", r["flash"], "checked", sum(seen.values()), "off", len(bad), bad[:4])
