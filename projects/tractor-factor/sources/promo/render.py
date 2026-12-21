#!/usr/bin/env python3
"""Stream ordered RGB pictures straight to an H.264/AAC release master.

Python 3.14 gives map a bounded buffer. The writer owns frame order and FFmpeg.
No RAM filesystem, device, display, temporary video or per-frame files required.
"""

import argparse
import json
import mmap
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor

from edit import SHOT, TOTAL, render_frame
from slate import MASTER, conform
from workshop import FPS, ROOT, H, W


def disable_default_captions(movie):
    """FFmpeg 9 sets Track_enabled on a lone mov_text track even with -disposition:s 0.

    Clear just this flag in the newly muxed caption track. Leave video, audio,
    chapter tracks, media payloads, lengths, offsets and the In_movie bit alone.
    The audit verifies flags and decodes all caption text and timestamps.
    """

    def children(blob, start, stop):
        while start < stop:
            if stop - start < 8:
                raise ValueError("truncated MP4 box")
            count = int.from_bytes(blob[start : start + 4], "big")
            header = 8
            if count == 1:
                count = int.from_bytes(blob[start + 8 : start + 16], "big")
                header = 16
            elif count == 0:
                count = stop - start
            if not header <= count <= stop - start:
                raise ValueError("invalid MP4 box size")
            yield blob[start + 4 : start + 8], start + header, start + count
            start += count

    with movie.open("r+b") as fp, mmap.mmap(fp.fileno(), 0) as blob:

        def pick(boxes, key):
            (match,) = [(lo, hi) for name, lo, hi in boxes if name == key]
            return match

        moov = pick(children(blob, 0, len(blob)), b"moov")
        if moov[1] > pick(children(blob, 0, len(blob)), b"mdat")[0]:
            raise ValueError("faststart required")
        targets = []
        for kind, lo, hi in children(blob, *moov):
            if kind != b"trak":
                continue
            media = pick(children(blob, lo, hi), b"mdia")
            handler, end = pick(children(blob, *media), b"hdlr")
            if blob[handler + 8 : handler + 12] != b"sbtl" or b"Sound effects" not in blob[handler:end]:
                continue
            tk, stop = pick(children(blob, lo, hi), b"tkhd")
            if stop < tk + 4 or blob[tk + 3] not in (2, 3):
                raise ValueError("unexpected track header")
            targets.append(tk + 3)
        (offset,) = targets
        blob[offset] &= 0xFE
        blob.flush()


def picture(i):
    img = render_frame(i)
    if img.size != (W, H) or img.mode != "RGB":
        raise ValueError((i, img.size, img.mode))
    return img.tobytes()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--threads", type=int, default=4)
    p.add_argument("--file", default=MASTER)
    a = p.parse_args()
    if sys.version_info < (3, 14) or not 1 <= a.workers <= 12:
        raise RuntimeError("Python 3.14, 1 to 12 workers")
    output = ROOT / "masters" / a.file
    if output.name != a.file or output.suffix != ".mp4" or output.exists():
        raise FileExistsError(output)
    manifest = json.loads((ROOT / "edit-list.json").read_text())
    if manifest != conform():
        raise RuntimeError("Stale edit list. Run slate.py.")
    # Force clean access to the beginning of each scene, including the inspection.
    times = ",".join(f"{s.start / FPS:.8f}" for s in SHOT[1:])
    cmd = [
        "ffmpeg",
        "-nostdin",
        "-loglevel",
        "warning",
        "-nostats",
        "-n",
        "-filter_threads",
        "1",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        f"{W}x{H}",
        "-framerate",
        str(FPS),
        "-i",
        "pipe:0",
        "-ch_layout",
        "stereo",
        "-i",
        str(ROOT / "masters" / "mix.wav"),
        "-f",
        "ffmetadata",
        "-i",
        str(ROOT / "chapters.ffmeta"),
        "-f",
        "srt",
        "-i",
        str(ROOT / "effects.en.srt"),
        "-map",
        "0:v:0",
        "-map",
        "1:a:0",
        "-map",
        "3:s:0",
        "-map_metadata",
        "2",
        "-map_chapters",
        "2",
        "-vf",
        "scale=out_color_matrix=bt709:in_range=full:out_range=tv:flags=bicubic+accurate_rnd+full_chroma_int,format=yuv420p,setparams=range=limited:color_primaries=bt709:color_trc=bt709:colorspace=bt709",
        "-colorspace",
        "bt709",
        "-color_trc",
        "bt709",
        "-color_primaries",
        "bt709",
        "-color_range",
        "tv",
        "-c:v",
        "libx264",
        "-preset",
        "medium",
        "-crf",
        "14",
        "-threads:v",
        str(a.threads),
        "-profile:v",
        "high",
        "-level:v",
        "4.2",
        "-maxrate",
        "54M",
        "-bufsize",
        "62M",
        "-g",
        "120",
        "-force_key_frames",
        times,
        "-x264-params",
        "colorprim=bt709:transfer=bt709:colormatrix=bt709:deblock=-1,-1:aq-mode=3:ref=3:rc-lookahead=30:lookahead-threads=1",
        "-c:a",
        "aac",
        "-b:a",
        "320k",
        "-ar",
        "48000",
        "-ac",
        "2",
        "-movflags",
        "+faststart",
        "-c:s",
        "mov_text",
        "-metadata:s:s:0",
        "language=eng",
        "-metadata:s:s:0",
        "handler_name=Sound effects",
        "-disposition:s:0",
        "0",
        "-video_track_timescale",
        "60000",
        str(output),
    ]
    began = time.perf_counter()
    with ProcessPoolExecutor(a.workers) as pool, subprocess.Popen(cmd, stdin=subprocess.PIPE) as proc:
        for j, buf in enumerate(
            pool.map(picture, range(TOTAL), chunksize=1, buffersize=2 * a.workers + 3)
        ):
            if len(buf) != W * H * 3:
                raise ValueError(j)
            proc.stdin.write(buf)
            if j % 240 == 0 or j == TOTAL - 1:
                print(f"{j + 1}/{TOTAL}  {(j + 1) / (time.perf_counter() - began):.1f} fps", flush=True)
        proc.stdin.close()
        if proc.wait():
            raise RuntimeError(proc.returncode)
    disable_default_captions(output)
    print(output.name, output.stat().st_size)


if __name__ == "__main__":
    main()
