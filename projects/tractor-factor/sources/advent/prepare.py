"""Verify all FFV1 takes and cache only selected windows for frame-exact editing."""

import hashlib
import json
import subprocess
import wave

import numpy as np

from timeline import FPS, HANDLES, HERE, HZ, SHOTS, SPF, TAKES, WORK, clips, guards, ranges, rows


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def info(name, selected):
    q = rows(name)
    root = TAKES / name
    src = root / "film.mkv"
    probe = json.loads(
        subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "stream=codec_name,r_frame_rate,width,height:packet=pts_time",
                "-select_streams",
                "v:0",
                "-of",
                "json",
                src,
            ]
        )
    )
    stream = probe["streams"][0]
    width, h = stream["width"], stream["height"]
    assert width in (320, 400) and h == 224
    assert stream["codec_name"] == "ffv1" and stream["r_frame_rate"] == "60/1"
    times = [float(p["pts_time"]) for p in probe["packets"]]
    assert len(times) == len(q) and all(abs(t - f / FPS) < 0.00051 for f, t in enumerate(times))
    assert all(
        x["frame"] == n and x["presentation"] == q[0]["presentation"] + n and x["samples"] == SPF
        for n, x in enumerate(q)
    )
    with wave.open(str(root / "sfx.wav")) as wav:
        assert wav.getframerate() == HZ and wav.getnchannels() == 2 and wav.getsampwidth() == 2
        assert wav.getnframes() == SPF * len(q)
    meta = {
        "take": name,
        "frames": len(q),
        "video": stream,
        "audio_samples": SPF * len(q),
        "recipe": (HERE / "inputs" / (name + ".txt")).read_text().strip(),
        "sha256": {p.name: sha(p) for p in sorted(root.iterdir()) if p.is_file()},
    }
    if not selected:
        return meta
    a, z = selected
    # Filter by decoded frame number so millisecond rounding cannot move a cut.
    cache = WORK / (name + ".rgb")
    subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-hide_banner",
            "-v",
            "error",
            "-xerror",
            "-threads",
            "2",
            "-filter_threads",
            "1",
            "-i",
            src,
            "-an",
            "-vf",
            f"trim=start_frame={a}:end_frame={z}",
            "-fps_mode",
            "passthrough",
            "-pix_fmt",
            "rgb24",
            "-threads",
            "1",
            "-f",
            "rawvideo",
            "-y",
            cache,
        ],
        check=True,
    )
    assert cache.stat().st_size == (z - a) * h * width * 3
    film = np.memmap(cache, mode="r", dtype="u1", shape=(z - a, h, width, 3))
    meta["cache"] = [a, z]
    meta["repeats"] = {}
    for s in SHOTS:
        for n, i in clips(s):
            if n != name:
                continue
            dup = [
                f
                for f in range(i + 1, i + s.length + HANDLES[s.key])
                if np.array_equal(film[f - a], film[f - a - 1])
            ]
            live = [
                f
                for f in dup
                if q[f]["mode"] == "LEVEL"
                and not q[f]["choosing"]
                and (q[f]["x"], q[f]["y"]) != (q[f - 1]["x"], q[f - 1]["y"])
            ]
            assert not live, (name, live)
            meta["repeats"][s.key] = {
                "count": len(dup),
                "moving_player": len(live),
                "first": dup[:5],
                "last": dup[-5:],
            }
    return meta


if __name__ == "__main__":
    guards()
    WORK.mkdir(parents=True, exist_ok=True)
    data = []
    for p in sorted((HERE / "inputs").glob("*.txt")):
        assert (TAKES / p.stem).is_dir(), p.stem
        i = info(p.stem, ranges().get(p.stem))
        data.append(i)
        print(i["take"], i["frames"], i.get("repeats", "survey"), flush=True)
    assert set(ranges()) <= {x["take"] for x in data}
    (HERE / "inventory.json").write_text(json.dumps(data, indent=2) + "\n")
    print(len(data), "takes /", sum(x["frames"] for x in data), "frames")
