"""Audit the mux and composition against the native recordings and beat sheet.

Two B frames may be coded in a different order from their presentation. Sort
presentation times for the clock audit. Compare *every* decoded moving picture
with its reduced pre-compression counterpart, not just the average frame rate.
Sound correlations follow the signpost production's waveform checks.
"""

import argparse
import hashlib
import json
import re
import subprocess

import numpy as np
from PIL import Image
from scipy import signal

from captions import CUES
from mix import cue, db, measure, rms, roll, source
from prepare import sha
from render import envelope, name
from timeline import (
    BY_KEY,
    CHAPTERS,
    DEST,
    FADE,
    FPS,
    HERE,
    HZ,
    INSPECTION,
    OUT,
    SHOTS,
    SPF,
    TOTAL,
    WORK,
    clips,
    guards,
)
from workbench import SIZE, cold, frame

CHECKS = DEST / "checks"
REVIEW = DEST / "review"


def read(cmd):
    return subprocess.check_output(cmd)


def probe(src, *opts):
    return json.loads(read(["ffprobe", "-v", "error", "-of", "json", *opts, src]))


def container(src, fmt):
    info = probe(src, "-show_chapters", "-show_format", "-show_streams")
    v, a, s, _ = info["streams"]
    assert v["codec_name"] == "h264" and (v["width"], v["height"]) == SIZE[fmt]
    assert v["pix_fmt"] == "yuv420p" and v["r_frame_rate"] == v["avg_frame_rate"] == "60/1"
    assert all(v[k] == "bt709" for k in ("color_space", "color_transfer", "color_primaries"))
    assert int(v["nb_frames"]) == TOTAL and v["sample_aspect_ratio"] == "1:1"
    for x in v, a:
        assert float(x["start_time"]) == 0 and abs(float(x["duration"]) - TOTAL / FPS) < 0.000001
    assert a["codec_name"] == "aac" and int(a["sample_rate"]) == HZ and a["channels"] == 2
    assert (
        s["tags"]["language"] == "eng"
        and not s["disposition"]["default"]
        and not s["disposition"]["forced"]
    )
    raw = read(
        ["ffmpeg", "-nostdin", "-v", "error", "-i", src, "-map", "0:s:0", "-f", "srt", "-"]
    ).decode()
    assert raw.strip() == (HERE / "effects.en.srt").read_text().strip() and raw.count("-->") == len(CUES)
    with open(src, "rb") as fp:
        first = fp.read(2**20)
        assert 0 < first.find(b"moov") < first.find(b"mdat")
    packets = probe(
        src, "-select_streams", "v:0", "-show_entries", "packet=pts_time,duration_time,flags"
    )["packets"]
    keys = {round(float(x["pts_time"]) * FPS) for x in packets if "K" in x["flags"]}
    t = np.array(sorted(float(x["pts_time"]) for x in packets))
    assert len(t) == TOTAL
    assert {INSPECTION, TOTAL - 1}.issubset(keys), "blackout must be independently decodable"
    pts_err = float(np.abs(t - np.arange(TOTAL) / FPS).max())
    assert pts_err < 1e-6 and all(abs(float(x["duration_time"]) - 1 / FPS) < 1e-6 for x in packets)
    chapters = []
    for (k, label), entry in zip(CHAPTERS, info["chapters"], strict=True):
        f = BY_KEY[k].start
        assert abs(float(entry["start_time"]) - f / FPS) < 1e-6
        assert entry["tags"]["title"] == label and f in keys, (k, label, entry)
        chapters.append([f, label])
    assert abs(float(info["chapters"][-1]["end_time"]) - TOTAL / FPS) < 1e-6
    return dict(
        file=src.name,
        bytes=src.stat().st_size,
        sha256=sha(src),
        size=SIZE[fmt],
        frames=TOTAL,
        fps=FPS,
        seconds=TOTAL / FPS,
        maximum_pts_error_s=round(pts_err, 10),
        video="H.264 High, limited range YUV420P, BT.709",
        faststart=True,
        chapter_keyframes=chapters,
        caption_cues=len(CUES),
        captions="English, selectable, off by default, exact SRT round trip",
    )


def correlate(clip, token, at, margin=SPF * 4):
    buf = clip[at - margin : at + len(token) + margin]
    r = signal.correlate(buf, token, mode="valid")
    k = int(np.argmax(r))
    coeff = float(r[k] / (np.linalg.norm(token) * np.linalg.norm(buf[k : k + len(token)])))
    return (k - margin, round(coeff, 4))


def decoded_audio(src):
    buf = read(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-xerror",
            "-threads",
            "1",
            "-i",
            src,
            "-map",
            "0:a:0",
            "-vn",
            "-f",
            "f32le",
            "pipe:1",
        ]
    )
    wave = np.frombuffer(buf, dtype="<f4").reshape(-1, 2)
    assert TOTAL * SPF <= len(wave) < TOTAL * SPF + 1024
    return wave[: TOTAL * SPF]


def audio(wave):
    meta = measure(wave)
    left, right = [round(float(db(rms(x))), 2) for x in wave.T]
    print("AAC", meta, left, right, flush=True)
    assert abs(meta["lufs"] + 15) <= 0.6 and meta["dbtp"] <= -1.5 and abs(left - right) < 1
    mono = wave.mean(axis=1)
    anchors = []
    # Two-stage correlation. Locate the generated effect in the raw live stem
    # and locate that performance in the decoded AAC. A note in the backing
    # track alone cannot establish that a sound was placed on the correct frame.
    checks = [
        ("loop", "bare", 2287, "circle"),
        ("service", "palm", 643, "ratchet"),
        ("service", "palm", 652, "level"),
        ("horn", "quack", 1949, "quack"),
        ("tour", "spring", 1796, "circle"),
        ("inspect", "spring", 3200, "thud"),
        ("inspect", "spring", 3224, "honk"),
        ("inspect", "spring", 3249, "honk"),
        ("exit", "", 220, "quack"),
    ]
    for key, take, i, e in checks:
        s = BY_KEY[key]
        token = cue(e)[:, 0]
        if take:
            native = source(take, i - 5, len(token) // SPF + 10).mean(axis=1)
            src_offset, src_score = correlate(native, token, 5 * SPF)
            ref = roll(native)[5 * SPF : 5 * SPF + len(token)]
            f = s.start + i - dict(clips(s))[take]
        else:
            ref = roll(token)
            f = s.start + i
            src_offset, src_score = 0, 1
        offset, score = correlate(mono, ref, f * SPF)
        anchors.append(
            dict(
                key=key,
                cue=e,
                frame=f,
                sample_offset=offset,
                match=score,
                native_offset=src_offset,
                native_match=src_score,
            )
        )
    spikes = BY_KEY["spikes"]
    for i in (795, 806):
        f = spikes.start + i - dict(clips(spikes))["power"]
        offset, score = correlate(mono, source("power", i, 9).mean(axis=1), f * SPF)
        anchors.append(
            dict(
                key="spikes",
                cue="impact",
                frame=f,
                sample_offset=offset,
                match=score,
                native_offset=0,
                native_match=1,
            )
        )
    print("Sync", [(a["cue"], a["sample_offset"], a["match"]) for a in anchors], flush=True)
    for a in anchors:
        assert (
            abs(a["native_offset"]) <= 8
            and a["native_match"] > 0.25
            and abs(a["sample_offset"]) <= 8
            and a["match"] > 0.35
        ), a
    changes = np.diff(wave, axis=0)
    boundaries = [
        {"key": s.key, "jump": round(float(np.max(np.abs(changes[s.start * SPF - 1]))), 5)}
        for s in SHOTS[1:]
    ]
    assert all(x["jump"] < 0.13 for x in boundaries), boundaries
    stats = [dict(key=s.key, **measure(wave[s.start * SPF : s.stop * SPF])) for s in SHOTS]
    print("Section levels", [(x["key"], x["lufs"]) for x in stats], flush=True)
    return dict(
        method="FFmpeg ebur128 and decoded waveform correlations, no listening pass.",
        hz=HZ,
        channels=2,
        samples_per_channel=len(wave),
        stereo_rms_dbfs=[left, right],
        chapters_and_inserts=stats,
        aligned_cues=anchors,
        cut_deltas=boundaries,
        **meta,
    )


def playback(fmt):
    log = (CHECKS / f"playback-{fmt}.txt").read_text()
    values = dict(re.findall(r"(\w+)=([^\s]+)", log))
    assert values["reason"] == "eof" and int(values["dropped"]) == int(values["decoder"]) == 0, values
    assert (
        abs(float(values["seconds"]) - TOTAL / FPS) < 0.6 and int(values["estimated_frame"]) >= TOTAL - 3
    )
    return values


def native_fade():
    # Compare every RGB value in the static header to the recorded game
    # reveal. There is no player, inspector or other moving art in this strip.
    s = BY_KEY["inspect"]
    box = (0, 0, 400, 25)
    plain = frame(s.take, s.first + FADE - 1).crop(box)
    worst = []
    for n in range(FADE):
        native = np.asarray(frame(s.take, s.first + n).crop(box), dtype="i2")
        editorial = np.asarray(cold(plain, FADE - n - 1, FADE), dtype="i2")
        worst.append(int(np.abs(native - editorial).max()))
    assert max(worst) <= 1, worst
    return dict(rectangle=list(box), max_rgb_error=worst)


def fade_audit(src, fmt):
    maxes = []
    ref = json.loads((WORK / (fmt + ".render.json")).read_text())
    assert ref["frames"] == TOTAL and ref["adjacent_identical_rgb"] == []
    # Check the actual H.264 outputs at full resolution, including the passenger
    # on the escaping tyre. Use the same limited-range BT.709 decoding as review.
    for f0, f1 in [(INSPECTION - FADE + 1, INSPECTION + FADE), (TOTAL - FADE, TOTAL)]:
        cmd = [
            "ffmpeg",
            "-v",
            "error",
            "-xerror",
            "-nostdin",
            "-threads",
            "2",
            "-ss",
            f"{f0 / FPS - 0.0005:.8f}",
            "-i",
            src,
            "-filter_threads",
            "1",
            "-an",
            "-frames:v",
            str(f1 - f0),
            "-vf",
            "scale=in_color_matrix=bt709,format=rgb24",
            "-threads",
            "1",
            "-f",
            "rawvideo",
            "-",
        ]
        w, h = SIZE[fmt]
        with subprocess.Popen(cmd, stdout=subprocess.PIPE) as fp:
            for f in range(f0, f1):
                cap = envelope(f)
                ceilings = ref["fade_rgb_max"][str(f)]
                assert np.all(ceilings <= cap), (f, ceilings, cap)
                data = fp.stdout.read(w * h * 3)
                assert len(data) == w * h * 3
                im = Image.frombytes("RGB", (w, h), data)
                high = [x[1] for x in im.getextrema()]
                if f in (INSPECTION, TOTAL - 1):
                    assert high == [0, 0, 0], (fmt, f, high)
                # Chroma subsampling can cause coloured edges to ring. Check
                # against the actual RGB signal too, not just a single pixel.
                hist = np.array(im.histogram()).reshape(3, 256).cumsum(1)
                q = [int(np.searchsorted(c, w * h * 0.999)) for c in hist]
                maxes.append(dict(frame=f, pre_encode=ceilings, movie=high, p999=q))
            assert fp.wait() == 0
    print(fmt, "fade frames", len(maxes), "fully black at", INSPECTION, TOTAL - 1, flush=True)
    return maxes


def contact(seq, path, cols, up=1):
    from PIL import ImageDraw
    import math

    iw, ih = seq[0][1].size
    w, h = round(iw * up), round(ih * up)
    out = Image.new("RGB", (w * cols, (h + 18) * math.ceil(len(seq) / cols)), (9, 14, 46))
    d = ImageDraw.Draw(out)
    for j, (f, im) in enumerate(seq):
        x, y = (j % cols) * w, j // cols * (h + 18)
        out.paste(im.resize((w, h), Image.Resampling.LANCZOS), (x, y))
        d.text((x + 6, y + h + 2), f"{f:04d}   {f / 60:.2f}s", fill=(255, 210, 31))
    out.save(path, quality=96, subsampling=0)


def pictures(src, fmt):
    dst = REVIEW / fmt
    dst.mkdir(parents=True, exist_ok=True)
    w, h = SIZE[fmt]
    w, h = w // 8, h // 8
    cmd = [
        "ffmpeg",
        "-v",
        "error",
        "-xerror",
        "-nostdin",
        "-threads",
        "2",
        "-i",
        src,
        "-filter_threads",
        "1",
        "-an",
        "-sn",
        "-vf",
        f"scale={w}:{h}:flags=area:in_color_matrix=bt709,format=rgb24",
        "-fps_mode",
        "passthrough",
        "-threads",
        "1",
        "-f",
        "rawvideo",
        "-",
    ]
    rgb_bytes = w * h * 3
    raw = np.memmap(WORK / (fmt + ".proxy"), dtype="u1", mode="r", shape=(TOTAL, h, w))
    clock = np.empty((TOTAL, h, w), dtype="u1")
    cuts = [s.start for s in SHOTS[1:]]
    # Also inspect every change of lens within a shot.
    cuts += [BY_KEY["service"].start + i - BY_KEY["service"].first for i in [634, 696, 702]]
    cuts += [BY_KEY["spikes"].start + i for i in [67, 130, 222]]
    cuts += [BY_KEY["finish"].start + i - BY_KEY["finish"].first for i in [2421, 2631, 2640]]
    cuts += [TOTAL - FADE]
    detail = set()
    for f in cuts:
        detail.update(range(f - 6, min(f + 15, TOTAL), 2))
    detail.update(range(0, TOTAL, 30))
    detail.update([INSPECTION, TOTAL - 1])
    stills = {}
    with subprocess.Popen(cmd, stdout=subprocess.PIPE) as ff:
        for f in range(TOTAL):
            data = ff.stdout.read(rgb_bytes)
            assert len(data) == rgb_bytes, (fmt, f, len(data))
            im = Image.frombytes("RGB", (w, h), data)
            if f in detail:
                stills[f] = im
            clock[f] = np.asarray(im.convert("L"))
        assert ff.stdout.read(1) == b"" and ff.wait() == 0
    mean = []
    stay = []
    dev = []
    for i in range(TOTAL):
        proxy = raw[i].astype("i2")
        v = clock[i].astype("i2")
        err = float(np.abs(proxy - v).mean())
        mean.append(err)
        if i and np.array_equal(clock[i - 1], clock[i]):
            stay.append(i)
        if 0 < i < TOTAL - 1 and err > 1:
            near = min(np.abs(v - raw[i - 1]).mean(), np.abs(v - raw[i + 1]).mean())
            if near + 1 < err:
                dev.append(i)
    print(
        fmt,
        "mean/worst absolute picture error",
        round(float(np.mean(mean)), 3),
        round(max(mean), 3),
        "held proxies",
        stay[:15],
        "out-of-step",
        dev[:15],
        flush=True,
    )
    assert max(mean) < 5 and not dev, (fmt, max(mean), dev[:10])
    # No holds on an active drive or moving graphic.
    assert not stay, (fmt, stay[:12])
    for i, start in enumerate(range(0, TOTAL, 600)):
        contact(
            [(f, stills[f]) for f in range(start, min(TOTAL, start + 600), 30)],
            dst / f"sheet-{i + 1:02d}.jpg",
            4 if fmt == "16x9" else 5,
        )
    for j in range(0, len(cuts), 4):
        seq = [
            (f, stills[f])
            for cut in sorted(cuts)[j : j + 4]
            for f in range(cut - 6, min(cut + 15, TOTAL), 2)
        ]
        contact(seq, dst / f"cuts-{j // 4 + 1:02d}.jpg", 11, 0.67 if fmt == "16x9" else 0.72)
    return dict(
        frames=TOTAL,
        proxy_size=[w, h],
        luma_mae=round(float(np.mean(mean)), 4),
        worst_luma_mae=round(max(mean), 4),
        worst_frame=int(np.argmax(mean)),
        identical_decoded_neighbours=stay,
        clock_errors=dev,
        sampled_cuts=sorted(cuts),
    )


def verify(fmt):
    src = OUT / name(fmt)
    stat = container(src, fmt)
    stat["fades"] = fade_audit(src, fmt)
    stat["pictures"] = pictures(src, fmt)
    stat["audio_pcm_hash"] = hashlib.sha256(decoded_audio(src).tobytes()).hexdigest()
    stat["playback"] = playback(fmt)
    return stat


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("formats", nargs="*")
    args = parser.parse_args()
    guards()
    CHECKS.mkdir(exist_ok=True, parents=True)
    fmts = args.formats or list(SIZE)
    for fmt in fmts:
        stat = verify(fmt)
        (CHECKS / (fmt + ".json")).write_text(json.dumps(stat, indent=2, ensure_ascii=False) + "\n")
    masters = [json.loads((CHECKS / (k + ".json")).read_text()) for k in SIZE]
    assert len({x["audio_pcm_hash"] for x in masters}) == 1
    for x in masters:
        assert sha(OUT / x["file"]) == x["sha256"]
    stats = audio(decoded_audio(OUT / name("16x9")))
    levels = [x["lufs"] for x in stats["chapters_and_inserts"]]
    assert np.abs(np.diff(levels)).max() <= 4
    assert all(
        x["bed_dbfs"] - x["level_dbfs"] <= 9
        for x in json.loads((HERE / "mix.json").read_text())["editorial"]
    )
    data = {
        "movies": masters,
        "native_fade": native_fade(),
        "shared_audio": stats,
        "native_frames": sum(x["frames"] for x in json.loads((HERE / "inventory.json").read_text())),
    }
    (HERE / "verified.json").write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    print(
        "Verified streams, keyframes, chapter text, captions, picture clocks, playback, fades and sound."
    )


if __name__ == "__main__":
    main()
