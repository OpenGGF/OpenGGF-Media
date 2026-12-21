#!/usr/bin/env python3
"""The farm safety film's stereo mix. Original SFX, music and cues stay private.

The captures have 800 stereo samples per presentation. The menu dance uses the
mod's generated-effects API and needs its own bus. The first fully captured menu
downbeat in the chosen excerpt is presentation 191. Measure the final AAC too.
"""

import json
import re
import subprocess
from functools import lru_cache

import numpy as np
from scipy import ndimage, signal
from scipy.io import wavfile

from edit import (
    CREDIT,
    LATCH,
    RESET,
    ROSETTE,
    SHOT,
    TAG,
    TOTAL,
    WHEELS,
    YARD,
    tyre_path,
)
from workshop import FPS, ROOT, b

HZ = 48000
SPF = HZ // FPS


def amp(db):
    return 10 ** (db / 20)


def rms(a):
    return float(np.mean(np.square(a, dtype="f8")) ** 0.5)


def db(a):
    return 20 * np.log10(np.maximum(a, 1e-10))


def level(a, target_db):
    return a * (amp(target_db) / rms(a))


@lru_cache(maxsize=3)
def read(path):
    sr, a = wavfile.read(path)
    assert sr == HZ and a.dtype == np.int16 and a.shape[1] == 2, (path, sr, a.shape)
    return a.astype("f") * (1.0 / 32768)


def source(name, start, count):
    w = read(ROOT / "takes" / name / "sfx.wav")
    assert 0 <= start and (start + count) * SPF <= len(w)
    return w[start * SPF : (start + count) * SPF].copy()


def cue(name):
    if len(name) == 2:
        return read(ROOT / "audio" / f"s2-sfx-{name}-paced.wav").copy()
    a = np.fromfile(ROOT / "art" / "cues" / (name + ".raw"), dtype="<i2").astype("f") / 32768
    return np.column_stack([signal.resample_poly(a, 2, 1)] * 2)


def ramp(a, left=0.0, right=0.0):
    for n, arr in [(round(left * SPF), a), (round(right * SPF), a[::-1])]:
        if n > 0:
            arr[:n] *= (0.5 - 0.5 * np.cos(np.linspace(0, np.pi, n, dtype="f")))[:, None]
    return a


def roll(a):
    return signal.sosfilt(signal.butter(2, 28, "highpass", fs=HZ, output="sos"), a, axis=0).astype("f")


def duck(a, start, end, ms, depth):
    # Cosine shoulders on a hand spotted music dip.
    n = int(ms * HZ / 1000)
    i, j = start * SPF, end * SPF
    k = np.linspace(0, np.pi, n, dtype="f")
    gain = amp(depth)
    a[i - n : i] *= (gain + (1 - gain) * (0.5 + 0.5 * np.cos(k)))[:, None]
    a[i:j] *= gain
    a[j : j + n] *= (gain + (1 - gain) * (0.5 - 0.5 * np.cos(k)))[:, None]


def linked(a, threshold=-26, ratio=4.0):
    # Volume differences between the generated clips and the driver can exceed 16 dB.
    # Ride once on both channels, preserving the alternating speaker sequence of rings.
    stride = 200
    x = np.sqrt((a.reshape(-1, 2 * stride) ** 2).mean(1))
    env = ndimage.maximum_filter1d(x, 8)
    env = ndimage.gaussian_filter1d(env, 3)
    excess = db(env) - threshold
    knee = 2 * np.logaddexp(0, excess * 0.5)
    gain = amp(-knee * (1 - 1 / ratio))
    y = np.interp(np.arange(len(a)), (np.arange(len(gain)) + 0.5) * stride, gain)
    a *= y.astype("f")[:, None]
    return a


def measure(x):
    cp = subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-nostats",
            "-nostdin",
            "-loglevel",
            "info",
            "-threads",
            "1",
            "-f",
            "f32le",
            "-ar",
            "48000",
            "-ac",
            "2",
            "-i",
            "pipe:0",
            "-filter_threads",
            "1",
            "-af",
            "ebur128=peak=true:framelog=verbose",
            "-f",
            "null",
            "-",
        ],
        input=x.astype("<f4", copy=False).tobytes(),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        check=True,
    )
    summary = cp.stderr.decode().split("Summary:")[-1]
    return {
        name: float(re.search(r"\b" + key + r":\s*([-+0-9.]+)", summary).group(1))
        for name, key in (("lufs", "I"), ("range_lu", "LRA"), ("dbtp", "Peak"))
    }


def limit(a, peak=-2.6):
    # A stereo-linked peak envelope with about 4 ms of lookahead, followed by a slow release.
    k = 40
    mx = np.abs(a.reshape(-1, k * 2)).max(1)
    floor = amp(peak)
    needed = np.minimum(1.0, floor / np.maximum(mx, 1e-7))
    future = ndimage.minimum_filter1d(needed, 13)
    slow = np.empty_like(future)
    v = 1.0
    for i, target in enumerate(future):
        v = min(target, 1 - (1 - v) * 0.981)
        slow[i] = v
    slow = ndimage.gaussian_filter1d(slow, 1.25)
    g = np.interp(np.arange(len(a)), (np.arange(len(slow)) + 0.5) * k, slow).astype("f")
    a *= g[:, None]
    return float(-db(g.min()))


def normalize(raw, target=-15.5):
    trim = target - measure(raw)["lufs"]
    for _ in range(3):
        out = raw * amp(trim)
        gr = limit(out)
        rep = measure(out)
        err = target - rep["lufs"]
        if abs(err) < 0.25:
            break
        trim += err
    if rep["dbtp"] > -1.9:
        out *= amp(-1.95 - rep["dbtp"])
        rep = measure(out)
    assert abs(rep["lufs"] - target) <= 0.6 and rep["dbtp"] <= -1.7, rep
    rep.update(gain_db=round(trim, 2), maximum_reduction_db=round(gr, 2))
    return out, rep


def mix():
    output = ROOT / "masters"
    output.mkdir(exist_ok=True)
    shape = (TOTAL * SPF, 2)
    bed = np.zeros(shape, "f")
    field = np.zeros_like(bed)
    fx = np.zeros_like(bed)
    notes = []

    def put(bus, start, w):
        i = start * SPF
        assert 0 <= i and i + len(w) <= len(bus)
        bus[i : i + len(w)] += w

    def drop(at, name, level_db, why, frames=None):
        x = cue(name)
        if frames is not None:
            x = x[: frames * SPF].copy()
            ramp(x, 0, 1.0)
        # Keep a lone editorial accent centred, even if a future driver pans it hard.
        x[:] = x.mean(axis=1)[:, None]
        x = level(roll(x), level_db)
        put(fx, at, x)
        bed_level = db(rms(bed[at * SPF : at * SPF + len(x)]))
        notes.append(
            {
                "frame": at,
                "cue": name,
                "role": why,
                "rms_db": level_db,
                "bed_db": round(float(bed_level), 2) if bed_level > -100 else None,
            }
        )

    hill = read(ROOT / "audio" / "s2-music-94-paced.wav")[: YARD * SPF]
    put(bed, 0, ramp(level(roll(hill), -30.2), 0.1, 0.85))
    # Lift the quiet half of the title phrase once the Giant Ring has decayed.
    duck(bed, b(10), b(16) - 18, 270, 4.8)
    # The menu loops in 32 beats of 24 frames. Start on bar three and resolve to
    # the first beat of the next pass. Leave a pocket of silence before the last joke.
    put(bed, RESET, ramp(level(roll(source("dance", 191, 600)), -28.1), 0.09, 6))
    for start, end, ms, depth in [
        (b(8), b(8) + 16, 80, -2.5),
        (738, 772, 86, -2.4),
        (1036, 1135, 80, -3.2),
        (1174, 1193, 55, -17),
        (1823, 1841, 62, -3),
        (CREDIT + 395, CREDIT + 405, 60, -1.2),
    ]:
        duck(bed, start, end, ms, depth)
    stems = []
    for s in SHOT:
        if s.clip == "studio" or s.name == "brand":
            continue
        x = roll(source(s.clip, s.src, s.length))
        if s.name == "inspect":
            # Keep the native space between the impact and its two flat honks.
            x *= 0.46
        else:
            x = linked(x * 1.25, -26 if s.name not in ("snow", "circles") else -27)
            if s.name == "horn":
                # Make room for the real squawk. No replacement cue here.
                pos = (1897 - s.src) * SPF
                x[pos : pos + 15 * SPF] *= 1.15
        ramp(x, 1.7 if s.transition == "wipe" else 0.45, 1.4)
        put(field, s.start, x)
        stems.append(
            {
                "take": s.clip,
                "from_frame": s.src,
                "to_frame_exclusive": s.src + s.length,
                "at_frame": s.start,
                "shot": s.name,
                "dbfs": round(float(db(rms(x))), 2),
            }
        )
    drop(0, "ignition", -28.4, "Packing label enters")
    drop(190, "thud", -25, "Loop passed")
    drop(b(8), "c3", -28.8, "Title reveal")
    drop(b(8) + 20, "e4", -27, "Safety strip locks")
    drop(b(8) + 111, "star", -28, "Enamel glints")
    for s in SHOT:
        if s.transition == "wipe":
            drop(s.start + 2, "ab", -31.5, "Colour bands", 19)
    for j, t in enumerate(LATCH):
        drop(b(40) + t, "ratchet", -28.7, "Catalogue part " + str(j + 1))
    drop(b(46) + 9, "oink", -28.2, "Flying pig")
    drop(b(48) + 2, "thud", -24, "Warranty stamp")
    for i, v in enumerate((0, 12, 24, 36)):
        drop(b(60) + v + 12, "e4", -28.5, "Tour pane " + str(i + 1))
    drop(b(63) + 12, "ba", -30, "World Tour banner")
    drop(b(76) + 119, "cursor", -28, "Field sign")
    drop(b(84) + 19, "cursor", -28, "Locator")
    drop(b(92) + ROSETTE - 2260, "c3", -30.2, "Pass rosette")
    drop(RESET, "ignition", -25.5, "Back to level one")
    drop(CREDIT + 16, "ba", -28, "Logo settles")
    for j, (offset, tyre, speed, duration, height) in enumerate(WHEELS):
        for k, (p, d, h) in enumerate(tyre_path(duration, height)[:3]):
            drop(
                CREDIT + offset + p + d,
                "thud",
                -27.2 - k * 2.7,
                "Loose " + ("front" if tyre else "rear") + " wheel",
                frames=10 - 2 * k,
            )
    drop(TAG + 10, "quack", -23.9, "Still under warranty")
    raw = bed + field + fx
    out, master = normalize(raw)
    assert np.all(np.isfinite(out)) and np.abs(out).max() < 1
    wavfile.write(output / "mix.wav", HZ, np.round(out * 2**23).astype("<i4") * 256)
    summary = {
        "hz": HZ,
        "samples_per_channel": len(out),
        "pre_encode": master,
        "stems": stems,
        "editorial_cues": notes,
        "music": [
            {"file": "audio/s2-music-94-paced.wav", "start": 0, "source": 0, "frames": YARD},
            {"file": "takes/dance/sfx.wav", "start": RESET, "source": 191, "frames": 600},
        ],
    }
    (ROOT / "mix.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(master)
    for s in SHOT:
        y = out[s.start * SPF : s.end * SPF]
        print(f"{s.name:14} RMS {db(rms(y)):5.1f} dBFS   peak {db(np.abs(y).max()):6.1f} dBFS")


if __name__ == "__main__":
    mix()
