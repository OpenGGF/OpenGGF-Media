#!/usr/bin/env python3
"""Verify the encoded film, including every timestamp, picture and sound cue.

A second, sequential walk of the composition is compared with the delivered
file's reduced pictures. Camera motion and typography are also reviewed at size.
No images, extracted sounds or full telemetry go into the public report.
"""

import json
import re
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from itertools import groupby
from pathlib import Path

import cv2
import numpy as np
from scipy import signal

from edit import SHOT, TOTAL, render_frame
from mix import HZ, SPF, cue, db, measure, rms, roll, source
from slate import CAPTIONS, CHAPTERS, MASTER, conform, dump, probe, sha
from workshop import FPS, ROOT, H, W

MOVIE = ROOT / "masters" / MASTER


def streams():
    info = probe(MOVIE, True)
    vs, au = info["streams"][:2]
    assert (
        vs["width"],
        vs["height"],
        vs["avg_frame_rate"],
        vs["codec_name"],
        vs["pix_fmt"],
        vs["color_space"],
        vs["color_range"],
    ) == (W, H, "60/1", "h264", "yuv420p", "bt709", "tv")
    assert vs["color_transfer"] == vs["color_primaries"] == "bt709"
    assert int(vs["nb_frames"]) == int(vs["nb_read_packets"]) == TOTAL
    assert (au["codec_name"], au["sample_rate"], au["channels"]) == ("aac", str(HZ), 2)
    for s in (vs, au, info["format"]):
        assert abs(float(s["duration"]) - TOTAL / FPS) < 0.0001
    assert len(CHAPTERS) == len(info["chapters"])
    for j, (start, title) in enumerate(CHAPTERS):
        end = CHAPTERS[j + 1][0] if j + 1 < len(CHAPTERS) else TOTAL
        c = info["chapters"][j]
        assert c["tags"]["title"] == title
        assert (
            abs(float(c["start_time"]) - start / FPS) < 0.001
            and abs(float(c["end_time"]) - end / FPS) < 0.001
        )
    cli = [
        "ffprobe",
        "-v",
        "error",
        "-select_streams",
        "v:0",
        "-show_entries",
        "packet=pts_time,duration_time,flags",
        "-of",
        "json",
        str(MOVIE),
    ]
    assert info["streams"][2]["codec_name"] == "mov_text"
    sub = json.loads(
        subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-select_streams",
                "s:0",
                "-show_entries",
                "stream_tags=language:stream_disposition=default,forced",
                "-of",
                "json",
                str(MOVIE),
            ]
        )
    )["streams"][0]
    assert (
        not sub["disposition"]["default"]
        and not sub["disposition"]["forced"]
        and sub["tags"]["language"] == "eng"
    ), sub
    captions = subprocess.check_output(
        ["ffmpeg", "-nostdin", "-v", "error", "-i", str(MOVIE), "-map", "0:s:0", "-f", "srt", "pipe:1"]
    ).decode()
    assert captions.strip() == (ROOT / "effects.en.srt").read_text().strip()
    packets = json.loads(subprocess.check_output(cli))["packets"]
    assert captions.count(" --> ") == len(CAPTIONS)
    seekable = {round(float(p["pts_time"]) * FPS) for p in packets if "K" in p["flags"]}
    chapter_frames = [start for start, _ in CHAPTERS]
    assert set(chapter_frames) <= seekable
    pts = sorted(float(d["pts_time"]) for d in packets)
    err = float(max(abs(np.array(pts) - np.arange(TOTAL) / FPS)))
    assert err < 0.000001 and all(abs(float(p["duration_time"]) - 1 / FPS) < 0.000001 for p in packets)
    return {
        "file": MOVIE.name,
        "bytes": MOVIE.stat().st_size,
        "sha256": sha(MOVIE),
        "frames": len(packets),
        "size": [W, H],
        "fps": FPS,
        "seconds": TOTAL / FPS,
        "chapter_count": len(info["chapters"]),
        "chapter_keyframes": chapter_frames,
        "captions": {"cues": len(CAPTIONS), "round_trip": True, **sub},
        "max_pts_error_s": round(err, 9),
        "video": vs,
        "audio": au,
    }


def sound():
    cmd = [
        "ffmpeg",
        "-nostdin",
        "-v",
        "error",
        "-xerror",
        "-threads",
        "1",
        "-i",
        str(MOVIE),
        "-map",
        "0:a:0",
        "-vn",
        "-c:a",
        "pcm_f32le",
        "-f",
        "f32le",
        "pipe:1",
    ]
    audio = np.frombuffer(subprocess.check_output(cmd), "<f4").reshape(-1, 2)
    assert TOTAL * SPF <= len(audio) < TOTAL * SPF + 1024
    audio = audio[: TOTAL * SPF]
    stats = measure(audio)
    left, right = [round(float(db(rms(a))), 2) for a in audio.T]
    assert -17 <= stats["lufs"] <= -14 and stats["dbtp"] <= -1.2 and abs(left - right) < 1
    print("Encoded", stats, "channels", left, right)
    sections = [dict(shot=s.name, **measure(audio[s.start * SPF : s.end * SPF])) for s in SHOT]
    # Anchor against the mod's exact generated waveform. Do not count a level change alone as sync.
    checks = [
        ("thisWayUp", "circle", 2287),
        ("service", "ratchet", 643),
        ("service", "level", 652),
        ("horn", "quack", 1897),
        ("circles", "circle", 1796),
        ("inspect", "thud", 3200),
        ("inspect", "honk", 3224),
        ("inspect", "honk", 3249),
        ("duck", "quack", 10),
    ]
    anchors = []
    for shot, name, frame in checks:
        s = next(a for a in SHOT if a.name == shot)
        f = s.start + frame - s.src
        # Some musical intervals repeat while the upgrade chord is still ringing.
        # Find the cue on its actual production stem, then find the complete stem
        # in the mix. A coincident note in the score cannot move a sync point.
        token = cue(name)[:, 0]
        margin = SPF * 5

        def correlate(segment, ref, margin=margin):
            corr = signal.correlate(segment, ref, "valid")
            i = int(np.argmax(corr))
            coeff = float(corr[i] / (np.linalg.norm(ref) * np.linalg.norm(segment[i : i + len(ref)])))
            return i - margin, round(coeff, 4)

        if s.clip == "studio":
            raw_off = 0
            raw_coeff = 1.0
            ref = roll(token)
        else:
            native = source(s.clip, frame - 5, len(token) // SPF + 10).mean(axis=1)
            raw_off, raw_coeff = correlate(native, token)
            ref = roll(native)[margin : margin + len(token)]
        segment = audio[f * SPF - margin : f * SPF + len(ref) + margin].mean(axis=1)
        off, coeff = correlate(segment, ref)
        anchors.append(
            {
                "shot": shot,
                "cue": name,
                "frame": f,
                "source_offset": raw_off,
                "source_match": raw_coeff,
                "sample_offset": off,
                "correlation": coeff,
            }
        )
        assert abs(raw_off) <= 8 and raw_coeff > 0.25 and abs(off) <= 8 and coeff > 0.35, anchors[-1]
    print("Anchor offsets", [(a["cue"], a["sample_offset"], a["correlation"]) for a in anchors])
    return dict(
        method="Encoded AAC decoded and measured with FFmpeg ebur128. No listening pass.",
        **stats,
        stereo_rms_dbfs=[left, right],
        pcm_frames=len(audio),
        chapters_and_inserts=sections,
        anchors=anchors,
    )


def reference(i):
    im = render_frame(i)
    return cv2.resize(np.asarray(im), (320, 180), interpolation=cv2.INTER_AREA)


def mae(a, b):
    return cv2.norm(a, b, cv2.NORM_L1) / a.size


def pictures(workers):
    # Expand 4:2:0 chroma at the source resolution before reducing RGB. Direct
    # YUV-to-thumbnail conversion otherwise exaggerates errors on saturated edges.
    # Downsample after decoding with the correct transfer matrix. Compare a new render at
    # every frame, including wipes, PTS joins, title holds and intentional cuts to black.
    cmd = [
        "ffmpeg",
        "-v",
        "error",
        "-xerror",
        "-nostdin",
        "-threads",
        "3",
        "-i",
        str(MOVIE),
        "-an",
        "-filter_threads",
        "1",
        "-vf",
        "scale=1920:1080:in_color_matrix=bt709:in_range=tv:out_range=full:flags=bilinear+accurate_rnd+full_chroma_int,format=rgb24,scale=320:180:flags=area,format=rgb24",
        "-fps_mode",
        "passthrough",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-",
    ]
    diff = []
    delta = []
    target = []
    suspect = []
    ref0 = prev = None
    with ProcessPoolExecutor(workers) as jobs, subprocess.Popen(cmd, stdout=subprocess.PIPE) as ff:
        for i, ref in enumerate(jobs.map(reference, range(TOTAL), buffersize=workers * 3)):
            block = ff.stdout.read(320 * 180 * 3)
            assert len(block) == 320 * 180 * 3, i
            im = np.frombuffer(block, np.uint8).reshape(180, 320, 3)
            err = mae(im, ref)
            diff.append(err)
            if ref0 is not None:
                src = mae(ref, ref0)
                got = mae(im, prev)
                if src > 0.5 and got < 0.3 * src:
                    suspect.append({"frame": i, "expected": round(src, 3), "measured": round(got, 3)})
                if err > 5.0 and mae(im, ref0) + 1 < err:
                    suspect.append({"frame": i, "possibly_repeated": True})
            else:
                got = src = 0
            delta.append(got)
            target.append(src)
            ref0 = ref
            prev = im
            if i % 720 == 719:
                print("checked", i + 1, "worst RGB MAE", round(max(diff), 3), flush=True)
        assert not ff.stdout.read(1) and ff.wait() == 0
    (ROOT / "proof").mkdir(exist_ok=True)
    np.savez_compressed(ROOT / "proof" / "motion.npz", rgb_mae=diff, motion=delta, reference=target)
    holds = []
    for quiet, indices in groupby(range(1, TOTAL), key=lambda j: target[j] < 0.025):
        seq = list(indices)
        if quiet and len(seq) >= 5:
            holds.append([seq[0] - 1, seq[-1] + 1])
    print(
        "Still spans",
        holds[:16],
        "unexpected motion losses",
        suspect[:6],
        "worst",
        int(np.argmax(diff)),
        max(diff),
    )
    assert len(diff) == TOTAL and max(diff) < 3 and not suspect
    return {
        "compared": len(diff),
        "review_size": [320, 180],
        "metric": "RGB mean absolute error in 8-bit code values",
        "mean": round(float(np.mean(diff)), 3),
        "maximum": round(max(diff), 3),
        "worst_frame": int(np.argmax(diff)),
        "detected_motion_losses": suspect,
        "review_holds": holds,
    }


def playback(log):
    raw = Path(log).read_text(errors="replace")
    assert "Decoded all streams" in raw
    matched = re.search(
        r"ROADWORTHY reason=(\S+) seconds=(\S+) last=(\S+) observations=(\d+) estimated_frame=(\d+) dropped=(\d+) decoder=(\d+) peak_av=(\S+)",
        raw,
    )
    if not matched:
        raise ValueError("Missing mpv result")
    reason, elapsed, last, n, f, v, a, sync = matched.groups()
    assert reason == "eof" and int(v) == 0 and int(a) == 0 and float(last) > TOTAL / FPS - 0.1
    assert abs(float(elapsed) - TOTAL / FPS) < 1.25
    return {
        "full_decode": "ffmpeg -v error -xerror succeeded",
        "method": "mpv 1x no-device automatic playback",
        "reason": reason,
        "elapsed_seconds": float(elapsed),
        "last_pts": float(last),
        "observations": int(n),
        "estimated_last_frame": int(f),
        "dropped": int(v),
        "decoder_dropped": int(a),
        "max_reported_avsync_seconds": float(sync),
    }


def main():
    if len(sys.argv) != 2:
        raise SystemExit("audit.py PATH_TO_PROJECTION_LOG")
    assert json.loads((ROOT / "edit-list.json").read_text()) == conform()
    result = {"master": streams(), "projection": playback(sys.argv[1]), "mix": sound()}
    result["motion"] = pictures(4)
    dump("verified.json", result)
    print("Verified", result["master"]["sha256"])


if __name__ == "__main__":
    main()
