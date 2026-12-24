"""Hash the external inputs. Do not export footage, media, private profiles or engine binaries."""

import argparse
import csv
import hashlib
import os
from pathlib import Path

from timeline import DEST, HERE, JAR_SHA, ROAD


def inputs():
    yield "local", DEST / "inputs", "OpenGGF-cacc2e9fb.jar"
    for family in (
        "FiraSansExtraCondensed-BlackItalic",
        "FiraSansExtraCondensed-Black",
        "FiraSans-Bold",
    ):
        yield "fonts", Path(os.environ["FONTS"]), family + ".ttf"
    for mark in ("openggf-avatar-circle-1024.png", "openggf-wordmark.svg"):
        yield "brand", Path(os.environ["BRAND"]), mark
    # The complete product shoot is a single library. Some poses, such as
    # the mid-installation frames, appear only briefly in the edit.
    for level in range(7):
        for t in range(96):
            yield "signpost", ROAD, f"art/turntable/t{level}-{t}.png"
    for item, count in [("wheel", 8), ("part", 12)]:
        for index in range(count):
            yield "signpost", ROAD, f"art/{item}-{index}.png"
    for filename in ("s2-music-94", "s2-sfx-ab", "s2-sfx-ba", "s2-sfx-e4"):
        yield "signpost", ROAD, "audio/" + filename + "-paced.wav"
    for name in "circle cursor honk ignition level oink quack ratchet star thud".split():
        yield "signpost", ROAD, f"art/cues/{name}.raw"


def inventory():
    for group, base, relative in inputs():
        path = base / relative
        with path.open("rb") as fp:
            digest = hashlib.file_digest(fp, "sha256").hexdigest()
        if group == "local" and digest != JAR_SHA:
            raise ValueError("Engine JAR differs from the one used for these takes")
        yield [group, relative, str(path.stat().st_size), digest]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record", action="store_true", help="write the manifest for a new revision")
    args = parser.parse_args()
    path = HERE / "dependencies.csv"
    data = [["root", "path", "bytes", "sha256"], *inventory()]
    if args.record:
        with path.open("w", newline="", encoding="utf-8") as fp:
            csv.writer(fp, lineterminator="\n").writerows(data)
    with path.open(newline="", encoding="utf-8") as fp:
        for actual, expected in zip(data, csv.reader(fp), strict=True):
            if actual != expected:
                raise ValueError("Different input: " + actual[0] + "/" + actual[1])
    print("Checked", len(data) - 1, "external inputs")


if __name__ == "__main__":
    main()
