"""Map the actions and make frame-accurate contact sheets from controller takes or the final encode."""

import csv
import math
import sys
import wave
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw

cv2.setNumThreads(1)
ROOT = Path(__file__).resolve().parent


def data(name):
    with (ROOT / "takes" / name / "state.csv").open() as f:
        return [
            {k: int(v) if v.lstrip("-").isnumeric() else v for k, v in row.items()}
            for row in csv.DictReader(f)
        ]


def survey(name):
    d = data(name)
    path = ROOT / "takes" / name
    with wave.open(str(path / "sfx.wav")) as f:
        assert f.getnframes() == sum(a["samples"] for a in d) and f.getframerate() == 48000
        s = np.frombuffer(f.readframes(f.getnframes()), "<i2").astype("f").reshape(-1, 800, 2) / 32768.0
        rms = np.sqrt(np.mean(s * s, axis=(1, 2)))
    print(
        name,
        len(d),
        np.array([np.percentile(rms, i) for i in (25, 50, 90, 99, 100)]).round(4),
        f"nonzero {np.sum(rms > 1e-4)}",
    )
    last = d[0]
    for a in d:
        events = []
        if last["mode"] != a["mode"]:
            events.append(a["mode"])
        if last["page"] != a["page"]:
            events.append(a["page"])
        if a["visit"] in (0, 37, 52, 60, 85, 107) and last["visit"] != a["visit"]:
            events.append("HP"[a["cover"]] + str(1 + a["part"]) + "@" + str(a["visit"]))
        if a["choosing"] != last["choosing"]:
            events.append("menu" if a["choosing"] else "select")
        if a["circle"] == 72 and last["circle"] != 72:
            events.append("circle")
        if a["inspection"] == 55 and a["page"] == "INSPECTION":
            events.append("whack")
        if a["dead"] and not last["dead"]:
            events.append("dead")
        if a["hurt"] and not last["hurt"]:
            events.append("hurt")
        if events:
            print(
                f" {a['frame']:4}   {a['x']:5} {a['y']:4}  scr {a['sx']:3} {a['sy']:3}   "
                f"{a['rings']:3} +{a['collected']:3}   {' '.join(events)}"
            )
        last = a


def sheet(path, frames, out, cols=4, w=400, tags=None):
    v = cv2.VideoCapture(str(path), cv2.CAP_FFMPEG, [cv2.CAP_PROP_N_THREADS, 2])
    assert v.isOpened(), path
    h = round(w * v.get(4) / v.get(3))
    canvas = Image.new("RGB", (cols * w, math.ceil(len(frames) / cols) * (h + 18)), "#0d162b")
    draw = ImageDraw.Draw(canvas)
    from workshop import face

    font = face("body", 14)
    for i, fr in enumerate(frames):
        if round(v.get(1)) != fr:
            v.set(1, fr)
        ok, im = v.read()
        assert ok and round(v.get(1)) == fr + 1, (path, fr, v.get(1))
        left = i % cols * w
        top = i // cols * (h + 18)
        draw.text(
            (left + 5, top),
            str(fr) + (f"  {tags[i]}" if tags is not None else ""),
            font=font,
            fill="white",
        )
        im = cv2.resize(
            im, (w, h), interpolation=cv2.INTER_NEAREST if w >= im.shape[1] else cv2.INTER_AREA
        )
        canvas.paste(Image.fromarray(im[:, :, ::-1]), (left, top + 18))
    canvas.save(out)
    v.release()


if __name__ == "__main__":
    (ROOT / "proof").mkdir(exist_ok=True)
    for n in sys.argv[1:]:
        if ":" not in n:
            survey(n)
            continue
        name, fn, cols, w, frames = n.split(":")
        movie = ROOT / "takes" / name / "film.mkv" if "/" not in name else ROOT / name
        fs = []
        for seg in frames.split(","):
            if "-" in seg:
                fs.extend(range(*map(int, seg.split("-"))))
            else:
                fs.append(int(seg))
        sheet(movie, fs, ROOT / "proof" / f"{fn}.png", int(cols), int(w))
