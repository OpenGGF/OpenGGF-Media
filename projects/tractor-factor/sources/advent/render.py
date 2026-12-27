"""Two independent 1080p60 compositions. Encode from native frames straight to the master.

Run prepare.py, mix.py, then this script. A small luma strip recorded before
compression lets verify.py compare the clock and all edited frames after mux.
"""

import argparse
import json
import subprocess
import time
import zlib

import numpy as np

from edit import picture
from timeline import DEST, EXIT, FADE, FPS, HERE, HZ, INSPECTION, OUT, SHOTS, TOTAL, WORK, guards
from workbench import SIZE, tape


def name(fmt):
    return "OpenGGF-Tractor-Factor-" + fmt + ".mp4"


def encode_audio():
    wav = DEST / "audio" / "mix.wav"
    temp = DEST / "audio" / "stereo.partial.m4a"
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-y",
            "-nostdin",
            "-threads",
            "1",
            "-filter_threads",
            "1",
            "-i",
            wav,
            "-map",
            "0:a:0",
            "-c:a",
            "aac",
            "-b:a",
            "256k",
            "-ar",
            str(HZ),
            "-movflags",
            "+faststart",
            "-movie_timescale",
            "48000",
            temp,
        ],
        check=True,
    )
    temp.replace(DEST / "audio" / "stereo.m4a")


def envelope(i):
    """RGB ceiling on every fully composed 21-step transition, both ends included."""
    if abs(i - INSPECTION) < FADE:
        u = abs(i - INSPECTION)
    elif i >= TOTAL - FADE:
        u = TOTAL - 1 - i
    else:
        return None
    return np.clip(round(255 * u / 7) - np.array([510, 255, 0]), 0, 255)


def preflight(fmt):
    indices = set()
    for s in SHOTS:
        indices.update((s.start, s.start + 8, s.start + 20, s.start + s.length // 2, s.stop - 1))
    indices.update((INSPECTION - 10, INSPECTION + 5, EXIT + 223, TOTAL - 6))
    for f in sorted(indices):
        im = picture(f, fmt)
        assert im.size == SIZE[fmt] and im.mode == "RGB"
    print("tested", len(indices), "frames", fmt, flush=True)


def encode(fmt, threads, crf=14):
    w, h = SIZE[fmt]
    out = OUT / name(fmt)
    temp = out.with_suffix(".partial.mp4")
    # Both full-black frames need a clean intra picture. Otherwise the
    # encoder can carry a few blue samples over from the previous step.
    keys = [s.start for s in SHOTS] + [TOTAL - 1]
    cues = ",".join(f"{f / FPS:.7f}" for f in keys)
    opts = [
        "ffmpeg",
        "-nostdin",
        "-hide_banner",
        "-loglevel",
        "error",
        "-xerror",
        "-y",
        "-filter_threads",
        "1",
        "-threads",
        "1",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        f"{w}x{h}",
        "-framerate",
        str(FPS),
        "-i",
        "pipe:0",
        "-i",
        str(DEST / "audio" / "stereo.m4a"),
        "-f",
        "ffmetadata",
        "-i",
        str(HERE / "chapters.ffmeta"),
        "-map",
        "0:v:0",
        "-map",
        "1:a:0",
        "-map_metadata",
        "2",
        "-map_chapters",
        "2",
        "-vf",
        "scale=in_range=full:out_range=tv:out_color_matrix=bt709:flags=accurate_rnd+full_chroma_int,format=yuv420p,setsar=1",
        "-fps_mode",
        "passthrough",
        "-c:v",
        "libx264",
        "-threads",
        str(threads),
        "-preset",
        "fast",
        "-tune",
        "animation",
        "-crf",
        str(crf),
        "-profile:v",
        "high",
        "-level:v",
        "4.2",
        "-x264-params",
        f"threads={threads}:lookahead-threads=1:keyint=120:min-keyint=10:ref=3:rc-lookahead=22:deblock=-1,-1",
        "-force_key_frames",
        cues,
        "-maxrate:v",
        "46M",
        "-bufsize:v",
        "55M",
        "-pix_fmt",
        "yuv420p",
        "-colorspace",
        "bt709",
        "-color_primaries",
        "bt709",
        "-color_trc",
        "bt709",
        "-color_range",
        "tv",
        "-movie_timescale",
        "48000",
        "-video_track_timescale",
        "60000",
        "-c:a",
        "copy",
        "-movflags",
        "+faststart",
        str(temp),
    ]
    stamps = {}
    prev = None
    dupe = []
    start = time.monotonic()
    with (
        open(WORK / (fmt + ".proxy"), "wb") as proxy,
        subprocess.Popen(opts, stdin=subprocess.PIPE) as ff,
    ):
        try:
            for f in range(TOTAL):
                if f % 180 == 0:
                    tape.cache_clear()
                    print(fmt, f, "of", TOTAL, f"{time.monotonic() - start:.1f}s", flush=True)
                im = picture(f, fmt)
                assert im.mode == "RGB" and im.size == (w, h)
                limits = envelope(f)
                if limits is not None:
                    extrema = [v[1] for v in im.getextrema()]
                    assert all(x <= z for x, z in zip(extrema, limits, strict=True)), (
                        f,
                        extrema,
                        limits,
                    )
                    stamps[f] = extrema
                buf = im.tobytes()
                token = zlib.crc32(buf)
                if token == prev:
                    dupe.append(f)
                prev = token
                proxy.write(im.reduce(8).convert("L").tobytes())
                ff.stdin.write(buf)
        finally:
            ff.stdin.close()
        assert ff.wait() == 0
    assert not dupe, dupe
    print("Finished", fmt, "in", round(time.monotonic() - start, 1), "s", flush=True)
    stats = {
        "frames": TOTAL,
        "adjacent_identical_rgb": dupe,
        "fade_rgb_max": stamps,
        "crf": crf,
        "video_threads": threads,
    }
    (WORK / (fmt + ".render.json")).write_text(json.dumps(stats, indent=2) + "\n")
    temp.replace(out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("formats", nargs="+", choices=["16x9", "9x16"])
    parser.add_argument("--threads", type=int, default=3)
    parser.add_argument("--proof", action="store_true")
    args = parser.parse_args()
    guards()
    OUT.mkdir(exist_ok=True, parents=True)
    if not args.proof:
        encode_audio()
    for fmt in args.formats:
        if args.proof:
            preflight(fmt)
        else:
            encode(fmt, args.threads)
