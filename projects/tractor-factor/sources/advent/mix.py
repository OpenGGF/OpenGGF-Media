"""One continuous 60 Hz cut of the existing Roadworthy? Hill Top recording.

Levels, side-chain and true-peak metering adapted from the original film's
mix.py. Existing native effects stay in sync with each take. Only the graphic
accents use the first film’s separate hand-spotted cue recordings.
SPDX-License-Identifier: GPL-3.0-only
"""

import json
import re
import subprocess
from functools import lru_cache
import numpy as np
from scipy import ndimage, signal
from scipy.io import wavfile

from timeline import (
    BY_KEY,
    DEST,
    EXIT,
    HERE,
    HZ,
    INSPECTION,
    LATCH,
    RETEST,
    ROAD,
    SHOTS,
    SPF,
    STAMP,
    TAKES,
    TOTAL,
    b,
    clips,
    guards,
)
from slates import BOUNCE

ROOT = ROAD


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
    w = read(TAKES / name / "sfx.wav")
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


def limit(a, peak=-2.8):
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


def normalize(raw, target=-15.0):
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
    guards()
    target = DEST / "audio"
    target.mkdir(exist_ok=True)
    sample_count = TOTAL * SPF
    hill = "s2-music-94-paced.wav"
    bed = level(roll(read(ROAD / "audio" / hill)[:sample_count]), -29.2)
    bed = ramp(bed, 0.1, 23)
    field = np.zeros_like(bed)
    graphics = np.zeros_like(bed)
    notes = []
    sources = []
    moves = []

    def ride(i, j, ms, amount, why):
        assert round(ms * HZ / 1000) <= i * SPF and j * SPF + round(ms * HZ / 1000) <= len(bed)
        duck(bed, i, j, ms, amount)
        moves.append(dict(start=i, end=j, shoulder_ms=ms, trim_db=amount, why=why))

    def drop(f, name, gain, role, frames=None):
        x = cue(name)
        if frames:
            x = ramp(x[: frames * SPF].copy(), 0.06, 0.96)
        x[:] = x.mean(axis=1)[:, None]
        x = ramp(level(roll(x), gain), 0.06, 0.25)
        start = f * SPF
        assert start >= 0 and len(x) + start <= len(graphics)
        graphics[start : start + len(x)] += x
        notes.append(
            dict(
                cue=name,
                frame=f,
                reason=role,
                level_dbfs=gain,
                samples=len(x),
                bed_dbfs=round(float(db(rms(bed[start : start + len(x)]))), 2),
            )
        )

    def native(s, name, first):
        raw = roll(source(name, first, s.length))
        if s.key == "inspect":
            raw *= 0.455
        else:
            raw = linked(raw * 1.18, -27 if s.key in ("spikes", "snow", "tour") else -26)
        # A-B sound focus. Left/top first, then the bottom/right boost.
        # No artificial impact. No effect duplicated between views.
        if name in ("power", "unarmed"):
            u = np.clip((np.arange(len(raw)) / SPF - 148) / 16, 0, 1)
            follow = 0.5 - 0.5 * np.cos(np.pi * u)
            raw *= (follow if name == "power" else 1 - follow)[:, None]
        if s.key == "horn":
            a = 1949 - first
            duck(raw, a, a + 14, 26, 1.55)
        raw = ramp(raw, 2 if s.cut == "bands" else 0.55, 1.85)
        at = s.start * SPF
        field[at : at + len(raw)] += raw
        sources.append(
            dict(
                key=s.key,
                take=name,
                start=s.start,
                source=first,
                frames=s.length,
                peak_db=round(float(db(np.max(np.abs(raw)))), 2),
            )
        )

    # There is only one music clip, from zero through the last picture.
    # The two deadpan honks need a near-silent hole in the same performance.
    horn = BY_KEY["horn"].start + 1949 - BY_KEY["horn"].first
    spikes = BY_KEY["spikes"].start
    ride(23, b(13), 285, 2.5, "Quiet opening phrase")
    ride(17, b(6) - 24, 225, 1.85, "Match the opening card to the drive")
    ride(BY_KEY["service"].start + 178, BY_KEY["service"].start + 240, 82, -1.9, "Spanner")
    ride(horn - 4, horn + 14, 64, -19, "Emergency duck")
    ride(spikes + 115, spikes + 141, 93, -2.4, "Dropped rings")
    ride(spikes + 166, spikes + 220, 90, -3.8, "Jet and two rows")
    ride(BY_KEY["finish"].start + 32, INSPECTION - 34, 344, 2.2, "Signpost")
    ride(INSPECTION - 2, RETEST - 6, 93, -48, "The inspector gets the last word")
    ride(EXIT + 218, EXIT + 233, 82, -9, "One remaining passenger")
    for s in SHOTS:
        for k, (name, a) in enumerate(clips(s)):
            if s.key == "tour" and k != 0:
                continue
            native(s, name, a)
        if s.cut == "bands":
            drop(s.start + 3, "ab", -31.6, "Band sweep", 17)
    drop(0, "ignition", -28.6, "Shed preview starts")
    drop(19, "e4", -28, "Tag lands")
    drop(78, "star", -29.3, "Tyre glint")
    drop(BY_KEY["loop"].start + 192, "thud", -25.6, "Packing-label tick")
    for n, t in enumerate(LATCH):
        drop(BY_KEY["parts"].start + t, "ratchet", -28.9, "Slot " + str(n + 1), 13)
    drop(BY_KEY["parts"].start + LATCH[-1] + 5, "oink", -28.2, "Flying pig")
    drop(BY_KEY["parts"].start + STAMP + 6, "thud", -25.1, "Warranty annulled")
    drop(BY_KEY["tour"].start + 16, "cursor", -27.8, "Route plate")
    drop(BY_KEY["space"].start + 19, "cursor", -27.5, "Locator")
    drop(RETEST, "ignition", -25.9, "New act")
    drop(EXIT + 16, "ba", -28.5, "Logo")
    for i, t in enumerate(BOUNCE[:4]):
        drop(EXIT + t, "thud", -27.1 - 2.4 * i, "Wheel touches down", 11 - 2 * i)
    drop(EXIT + 220, "quack", -24.9, "Still under warranty")
    mix, stats = normalize(bed + field + graphics)
    assert np.all(np.isfinite(mix)) and np.max(np.abs(mix)) < 1
    wavfile.write(target / "mix.wav", HZ, np.rint(mix * 2**23).astype("<i4") * 256)
    summary = {
        "hz": HZ,
        "samples_per_channel": len(mix),
        "pre_encode": stats,
        "music": dict(original="signpost/audio/" + hill, first_sample=0, end_sample=len(mix)),
        "music_rides": moves,
        "native": sources,
        "editorial": sorted(notes, key=lambda a: a["frame"]),
        "scene_rms_db": {
            s.key: round(float(db(rms(mix[s.start * SPF : s.stop * SPF]))), 2) for s in SHOTS
        },
    }
    (HERE / "mix.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(stats)
    print(summary["scene_rms_db"])


if __name__ == "__main__":
    mix()
