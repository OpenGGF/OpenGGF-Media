#!/usr/bin/env python3
"""Check the four winning portraits in the Roadworthy controller recordings.

Inputs are lossless takes from capture.sh. The mask follows the outside of the
48 x 32 board. Compare its pattern of ink indices independently of the four
games' palettes, then put the original pixels side by side at eight times size.
"""

import hashlib
import json

from PIL import Image, ImageDraw

from workshop import GOLD, NAVY, ROOT, WHITE, face, frame, rows

# Take, frame, left and top of the live board, caption and source game.
SIGNS = [
    ("spring", 2581, 137, 146, "Green Hill", "Sonic 1"),
    ("double", 3710, 136, 135, "Emerald Hill", "Sonic 2"),
    ("bounce", 5665, 175, 135, "Angel Island", "Sonic 3 & Knuckles"),
    ("coastcd", 3240, 137, 124, "Palmtree Panic", "Sonic CD"),
]
# The mod's FinishSign drawing, read left to right, top to bottom. Skip transparent
# pixels and number the remaining colours by first use, starting at zero.
DRAWING = "8546d64c56600ea4cf29d8680158700845be0ba3295bd149a27fc22e9d8684e0"


def check(image):
    insets = [21, 21, 2, 1] + [0] * 26 + [1, 2]
    inks = {}
    samples = bytearray()
    pattern = bytearray()
    for row, margin in zip(image, insets, strict=True):
        for rgb in row[margin : 48 - margin]:
            pixel = bytes(rgb)
            samples.extend(pixel)
            pattern.append(inks.setdefault(pixel, len(inks)))
    assert len(inks) == 9 and len(pattern) == 1440
    assert hashlib.sha256(pattern).hexdigest() == DRAWING
    return hashlib.sha256(samples).hexdigest()


def main():
    proof = ROOT / "proof"
    proof.mkdir(exist_ok=True)
    result = Image.new("RGB", (1328, 1296), NAVY)
    draw = ImageDraw.Draw(result)
    comparisons = []
    for j, (take, i, x, y, zone, game) in enumerate(SIGNS):
        run = rows(take)
        assert run[i]["mode"] == "LEVEL" and run[i]["act"] == 0
        finish = next(a["frame"] for a in run[i:] if a["page"] == "INSPECTION")
        current = frame(take, i)
        colour = check(current[y : y + 32, x : x + 48])
        comparisons.append(
            {
                "take": take,
                "frame": i,
                "board_xy": [x, y],
                "rgb_sha256": colour,
                "inspection_frame": finish,
            }
        )
        # Keep the full pole and CD foot. The neighbouring vehicle stays outside the crop.
        tile = Image.fromarray(current[y - 10 : y + 62, x - 16 : x + 64])
        assert tile.size == (80, 72)
        left, top = 16 + 656 * (j % 2), 8 + 640 * (j // 2)
        draw.text((left + 4, top + 26), zone.upper(), font=face("title_it", 34), fill=GOLD, anchor="lm")
        draw.text((left + 636, top + 26), game, font=face("title", 28), fill=WHITE, anchor="rm")
        result.paste(tile.resize((640, 576), Image.Resampling.NEAREST), (left, top + 52))
    report = {"pattern_sha256": DRAWING, "visible_pixels": 1440, "captures": comparisons}
    (ROOT / "signposts.json").write_text(json.dumps(report, indent=2) + "\n")
    result.save(proof / "Four-finishes.png", optimize=True)


if __name__ == "__main__":
    main()
