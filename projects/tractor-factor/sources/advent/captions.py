"""Optional English sound captions for this edit. Timings are on the movie clock."""

import mmap
import subprocess

from timeline import DEST, FPS, HERE, HZ, OUT, TOTAL
from render import name


CUES = [
    (0, 181, "[Engine starts. Hill Top Zone plays.]"),
    (209, 269, "[Checkpoint chimes]"),
    (300, 381, "[Rings chime in quick succession]"),
    (386, 435, "[Thump]"),
    (520, 583, "[Three rings chime]"),
    (626, 660, "[Two more rings]"),
    (661, 739, "[Ratchet clicks. Upgrade jingle.]"),
    (818, 874, "[Three more rings chime]"),
    (1012, 1040, "[Upgrade jingle]"),
    (1044, 1094, "[A duck quacks]"),
    (1115, 1199, "[Six clicks of a ratchet]"),
    (1201, 1232, "[Oink!]"),
    (1239, 1290, "[Thud]"),
    (1519, 1563, "[Rings scatter]"),
    (1566, 1640, "[Jet fires. Spikes shatter.]"),
    (1831, 1937, "[Rings and two jingles overlap]"),
    (2040, 2157, "[Rings chime faster and faster]"),
    (2232, 2318, "[Three rings chime]"),
    (2653, 2758, "[Signpost whirs]"),
    (2835, 2918, "[Shimmering chime]"),
    (2973, 3024, "[Music drops out]"),
    (3029, 3052, "[Crash!]"),
    (3053, 3126, "[Two very flat honks]"),
    (3158, 3284, "[Engine restarts. Music returns.]"),
    (3342, 3457, "[A tyre bounces]"),
    (3535, 3580, "[Quack.]"),
]


def tc(f):
    ms = round(f * 1000 / FPS)
    sec, ms = divmod(ms, 1000)
    m, s = divmod(sec, 60)
    return f"00:{m:02d}:{s:02d},{ms:03d}"


def write():
    blocks = []
    last = 0
    for k, (a, b, caption) in enumerate(CUES, 1):
        assert last <= a < b <= TOTAL
        last = b
        blocks.append(f"{k}\n{tc(a)} --> {tc(b)}\n{caption}\n")
    data = "\n".join(blocks)
    (HERE / "effects.en.srt").write_text(data)
    return data


# Track guard from Roadworthy? signpost/render.py (GPL-3.0-only).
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
            if (
                blob[handler + 8 : handler + 12] != b"sbtl"
                or b"English (sound)" not in blob[handler:end]
            ):
                continue
            tk, stop = pick(children(blob, lo, hi), b"tkhd")
            if stop < tk + 4 or blob[tk + 3] not in (2, 3):
                raise ValueError("unexpected track header")
            targets.append(tk + 3)
        (offset,) = targets
        blob[offset] &= 0xFE
        blob.flush()


def mux(fmt, source=None):
    data = write()
    src = OUT / name(fmt) if source is None else source
    temp = src.with_suffix(".captioned.mp4")
    subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-xerror",
            "-y",
            "-i",
            src,
            "-i",
            HERE / "effects.en.srt",
            "-i",
            DEST / "audio" / "stereo.m4a",
            "-map",
            "0:v:0",
            "-map",
            "2:a:0",
            "-map",
            "1:s:0",
            "-map_chapters",
            "0",
            "-map_metadata",
            "0",
            "-c:v",
            "copy",
            "-bsf:v",
            "h264_metadata=colour_primaries=1:transfer_characteristics=1:matrix_coefficients=1:video_full_range_flag=0",
            "-colorspace",
            "bt709",
            "-color_primaries",
            "bt709",
            "-color_trc",
            "bt709",
            "-c:a",
            "copy",
            "-c:s",
            "mov_text",
            "-disposition:s:0",
            "0",
            "-metadata:s:s:0",
            "language=eng",
            "-metadata:s:s:0",
            "handler_name=English (sound)",
            "-movie_timescale",
            str(HZ),
            "-video_track_timescale",
            "60000",
            "-movflags",
            "+faststart+write_colr",
            temp,
        ],
        check=True,
    )
    disable_default_captions(temp)
    sub = subprocess.check_output(
        ["ffmpeg", "-nostdin", "-v", "error", "-i", temp, "-map", "0:s:0", "-f", "srt", "-"]
    ).decode()
    assert sub.strip() == data.strip()
    temp.replace(src)
    print(fmt, len(CUES), "sound captions verified")


if __name__ == "__main__":
    for fmt in ("16x9", "9x16"):
        mux(fmt)
