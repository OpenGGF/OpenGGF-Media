#!/usr/bin/env python3
"""Conform the tractor film. Check controller takes, timing and the measured events.

The two command modes separate cataloguing every production attempt from
validating only the plates needed for the cut. Public metadata contains no frames.
"""

import argparse
import hashlib
import json
import subprocess
import wave
from dataclasses import asdict
from itertools import pairwise
from pathlib import Path

from edit import CREDIT, RESET, SHOT, TAG, TOTAL, TOUR, YARD
from survey import data
from workshop import FPS, ROOT, b, rows

ENGINE = "6884299450f10138f80c3dece22bf168e45c3672"
BRAND = "2a915fb3c52f4f119ffcc1e29327ad38a7189d04"
CHAPTERS = [
    (0, "This way up"),
    (b(16), "Ring for service"),
    (b(28), "Emergency duck"),
    (b(40), "Optional extras"),
    (b(52), "Crop circles"),
    (b(60), "One World Tour"),
    (b(68), "Stay in the field"),
    (b(92), "The driving test"),
    (YARD, "Second opinion"),
    (CREDIT, "Tractor Factor"),
]
KEEP = {"dance"} | {s.clip for s in SHOT if s.clip != "studio"} | {q[1] for q in TOUR}
THEATRE = "Tractor Factor | Roadworthy?"
MASTER = "Tractor-Factor-Roadworthy.mp4"
LENSES = {"service": [628, 694], "horn": [1862, 1904], "finish": [2421, 2599]}
NOTES = {
    "dairy": "Double Emerald Hill loop, protective bubble covers the tyres.",
    "orbit": "Wide Doomsday test shows unpainted right margin. Replaced by vacuum.",
    "duster": "Wide Sky Chase test shows unpainted right margin. Replaced by plane.",
    "meadow": "Green Hill scouting, did not clear the act.",
    "pig": "Green Hill scouting, did not clear the act.",
    "hilltop": "Green Hill jump timing trial. Missed the upper path.",
    "bumper": "Blocked on the spring, then dropped into spikes.",
    "trough": "Manual routing attempt, missed the spring jump.",
    "chop": "Later jump also missed the spring.",
    "yolk": "Cleared. Manual menu interrupts the first loop and the hen is absent.",
    "acres": "Clear in 320 wide, different haul and a traffic jam verdict.",
    "harrow": "368 wide run did not survive the spring.",
    "truffle": "Mushroom Hill camera and route less suitable for comparison.",
    "pinball": "Casino Night candidate. Much of the take is a slot reel.",
    "quartz": "Quartz Quadrant candidate. Star flashes competed with the other three views.",
    "dance": "Only the uninterrupted title dance supplies audio. No level footage.",
    "spring": "Native loop bonus, goal, result, hen verdict and Act 2 restart.",
    "orchard": "Title footage only. Its prompt is below the cut and its music is excluded.",
    "croft": "Unshielded Green Hill bridge in the first panel. Continues to a clear.",
    "double": "One live selection of Emergency duck. Replaced as the opening take due to shield.",
    "bare": "Clear view of the tyres through a complete loop and a second inversion.",
    "island": "Opening waterfall and descent. Exit the pane before the first hit.",
    "vacuum": "Original 320 display, all activity within the intended viewport.",
    "plane": "Native width, no lateral input after starting the act. Three pickups.",
    "factory": "Chemical Plant piping and steep descent.",
    "stars": "Stardust Speedway in the present, before the star field.",
    "palm": "Palmtree Panic in the present, first ring threshold and climb.",
    "chalet": "IceCap on the automatic snowboard run. Camera world Y wraps modulo 2048.",
}


def probe(path, packets=False):
    p = subprocess.run(
        ["ffprobe", "-v", "error"]
        + (["-count_packets"] if packets else [])
        + [
            "-show_entries",
            "stream=codec_name,width,height,avg_frame_rate,pix_fmt,sample_rate,channels,nb_read_packets,duration,nb_frames,color_space,color_range,color_transfer,color_primaries:format=duration:chapter=start_time,end_time:chapter_tags=title",
            "-of",
            "json",
            str(path),
        ],
        check=True,
        stdout=subprocess.PIPE,
    )
    return json.loads(p.stdout)


def sha(path):
    with Path(path).open("rb") as src:
        return hashlib.file_digest(src, "sha256").hexdigest()


def dump(file, obj):
    (ROOT / file).write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n")


def take_info(name):
    base = ROOT / "takes" / name
    d = data(name)
    recipe = (ROOT / "inputs" / f"{name}.txt").read_text().strip().split()
    v = probe(base / "film.mkv", True)
    (stream,) = v["streams"]
    assert stream["codec_name"] == "ffv1" and stream["pix_fmt"] == "bgr0"
    assert (
        stream["height"] == 224
        and stream["width"] == int(recipe[0])
        and stream["avg_frame_rate"] == "60/1"
    )
    assert (
        len(d) == int(stream["nb_read_packets"])
        and abs(float(v["format"]["duration"]) - len(d) / FPS) < 0.001
    )
    assert all(
        a["frame"] == j and a["samples"] == 800 and a["presentation"] == d[0]["presentation"] + j
        for j, a in enumerate(d)
    )
    with wave.open(str(base / "sfx.wav")) as h:
        assert (h.getframerate(), h.getnchannels(), h.getsampwidth(), h.getnframes()) == (
            48000,
            2,
            2,
            len(d) * 800,
        )
    z = next(a for a in d if a["mode"] == "LEVEL")
    assert z["area"] == "zone." + recipe[1] and z["act"] == int(recipe[2])
    assert d[0]["page"] == "TITLE"
    levels = [a for a in d if a["mode"] == "LEVEL"]
    clear = next((a["frame"] for a in d if a["page"] == "INSPECTION"), None)
    death = next((a["frame"] for a in levels if a["dead"]), None)
    circles = [
        a["frame"] for j, a in enumerate(d) if j and a["circle"] == 72 and d[j - 1]["circle"] != 72
    ]
    return {
        "name": name,
        "recipe": f"inputs/{name}.txt",
        "used_in_cut": name in KEEP,
        "game": {
            "ONE": "Sonic 1",
            "TWO": "Sonic 2",
            "THREE": "Sonic 3 & Knuckles",
            "CD": "Sonic CD (USA)",
        }[z["stage"]],
        "area": z["area"],
        "zone_index": z["zone"],
        "act_index": z["act"],
        "first_level_frame": z["frame"],
        "width": stream["width"],
        "height": stream["height"],
        "source_frames": len(d),
        "source_seconds": round(len(d) / FPS, 6),
        "max_collected": max(a["collected"] for a in levels),
        "first_dead": death,
        "inspection": clear,
        "crop_circles": circles,
        "result": "clear" if clear is not None else "died" if death is not None else "excerpt",
        "review": NOTES[name],
        "sha256": {f.name: sha(f) for f in sorted(base.iterdir()) if f.is_file()},
    }


def event_check():
    # Only the physical result source is named here. The display dial and captions prove nothing alone.
    events = [
        (
            "thisWayUp",
            "bare",
            2287,
            "Emerald Hill loop",
            {"circle": 72, "air": 0, "guards": 1, "installed": 3},
        ),
        ("service", "palm", 615, "First call", {"collected": 5, "visit": 0}),
        ("service", "palm", 652, "Corn drill", {"visit": 37, "installed": 1, "part": 0, "cover": 0}),
        ("service", "palm", 667, "Approval sparkle", {"visit": 52}),
        ("horn", "double", 1755, "Parts menu opens", {"choosing": 1, "cover": 0}),
        ("horn", "double", 1788, "Choose Emergency duck", {"choosing": 1, "cover": 1}),
        ("horn", "double", 1874, "Duck fitted", {"visit": 37, "installed": 3, "part": 2, "cover": 1}),
        ("horn", "double", 1897, "First quack", {"visit": 60, "part": 2, "cover": 1}),
        ("circles", "spring", 1795, "Before circle", {"rings": 50, "turn": -220}),
        (
            "circles",
            "spring",
            1796,
            "Five bonus rings",
            {"rings": 55, "circle": 72, "air": 0, "installed": 4},
        ),
        ("snow", "chalet", 514, "Snowbound service", {"visit": 37, "installed": 1}),
        ("flight", "plane", 543, "Third airborne pickup", {"collected": 3}),
        ("orbit", "vacuum", 900, "Helicopter hen in orbit", {"installed": 5, "part": 4, "cover": 1}),
        (
            "finish",
            "spring",
            2427,
            "Signpost approach",
            {"act": 0, "installed": 5, "part": 4, "cover": 1},
        ),
        ("finish", "spring", 2698, "Pass card visible", {"act": 0, "rings": 76}),
        ("inspect", "spring", 3146, "Inspection begins", {"page": "INSPECTION", "inspection": 1}),
        (
            "inspect",
            "spring",
            3200,
            "Impact",
            {"page": "INSPECTION", "inspection": 55, "part": 4, "cover": 1},
        ),
        ("inspect", "spring", 3224, "First honk", {"inspection": 79}),
        ("inspect", "spring", 3249, "Second honk", {"inspection": 104}),
        ("retest", "spring", 3561, "Act 2, bare tractor", {"act": 1, "installed": 0, "collected": 0}),
    ]
    result = []
    for shot, n, i, why, check in events:
        a = rows(n)[i]
        s = next(t for t in SHOT if t.name == shot)
        assert n == s.clip and s.src <= i < s.src + s.length
        for k, v in check.items():
            assert a[k] == v, (n, i, k, v, a[k])
        result.append(
            {"at": s.start + i - s.src, "clip": n, "source_frame": i, "action": why, "observed": check}
        )
    return result


# Optional closed captions. The instructions, verdict and other dialogue are already on screen.
CAPTIONS = [
    (0, 94, "[Hill Top Zone music starts]"),
    (106, 177, "[Rings chime through the loop]"),
    (190, 240, "[Thump!]"),
    (259, 334, "[Shimmering chime]"),
    (601, 670, "[Three rings chime]"),
    (707, 746, "[Two more rings]"),
    (747, 829, "[Ratchet clicks, then a rising jingle]"),
    (1149, 1176, "[Upgrade jingle]"),
    (1177, 1250, "[Music dips. A duck quacks.]"),
    (1325, 1488, "[Ratchet clicks to the beat]"),
    (1497, 1550, "[Oink!]"),
    (1554, 1601, "[Thud!]"),
    (1777, 1860, "[Rings chime. Two jingles overlap.]"),
    (2269, 2360, "[Rapid ring chimes and a ratchet]"),
    (2534, 2614, "[Three rings chime]"),
    (3142, 3265, "[The signpost whirs]"),
    (3314, 3394, "[Shimmering chime]"),
    (YARD, YARD + 50, "[Music cuts out]"),
    (YARD + 54, YARD + 77, "[Crunch!]"),
    (YARD + 78, YARD + 154, "[Two very flat honks]"),
    (RESET, RESET + 125, "[A jaunty barn dance starts]"),
    (CREDIT + 87, CREDIT + 165, "[A tyre bounces]"),
    (CREDIT + 272, CREDIT + 344, "[A smaller tyre follows]"),
    (TAG + 10, TAG + 57, "[Quack.]"),
]


def subtitles():
    def timing(frame):
        secs, ms = divmod(round(frame * 1000 / FPS), 1000)
        return f"00:{secs // 60:02}:{secs % 60:02},{ms:03}"

    out = []
    prev = 0
    for j, (start, end, text) in enumerate(CAPTIONS):
        assert prev <= start < end <= TOTAL
        out.extend([str(j + 1), timing(start) + " --> " + timing(end), text, ""])
        prev = end
    (ROOT / "effects.en.srt").write_text("\n".join(out))


def chapters():
    header = [
        ";FFMETADATA1",
        f"title={THEATRE}",
        "artist=OpenGGF",
        "comment=Farm Safety Film No. 01. Controller footage of the Tractor Factor example mod.",
    ]
    for (start, title), end in zip(CHAPTERS, [i for i, _ in CHAPTERS[1:]] + [TOTAL]):
        assert 0 <= start < end <= TOTAL
        header.extend(["[CHAPTER]", "TIMEBASE=1/60", f"START={start}", f"END={end}", f"title={title}"])
    (ROOT / "chapters.ffmeta").write_text("\n".join(header) + "\n")


def conform():
    assert SHOT[0].start == 0 and SHOT[-1].end == TOTAL
    assert all(a.end == z.start for a, z in pairwise(SHOT))
    with wave.open(str(ROOT / "masters" / "mix.wav")) as h:
        assert h.getnframes() == TOTAL * 800 and h.getframerate() == 48000 and h.getnchannels() == 2
    cuts = []
    edl = []
    uses = []
    for j, s in enumerate(SHOT):
        assert s.length > 0
        shots = asdict(s)
        shots["kind"] = (
            "editorial artwork"
            if s.clip == "studio"
            else "hosted mod page"
            if s.name in ("brand", "inspect")
            else "controller gameplay"
        )
        shots["end_seconds"] = round(s.end / FPS, 6)
        # A handle is extra picture under the next transition. There is no second native soundtrack.
        after = SHOT[j + 1].transition if j + 1 < len(SHOT) else ""
        handle = {"wipe": 17, "grid": 52}.get(after, 0)
        shots.update(
            seconds=round(s.length / FPS, 6),
            picture_handle=handle,
            at_seconds=round(s.start / FPS, 6),
            source_seconds=round(s.src / FPS, 6),
        )
        if s.name in LENSES:
            shots["lens_cuts"] = [s.start + i - s.src for i in LENSES[s.name]]
            cuts.extend(shots["lens_cuts"])
        if s.start:
            cuts.append(s.start)
        if s.clip != "studio":
            inputs = TOUR if s.name == "quartet" else [(s.name, s.clip, s.src, 0)]
            shots["picture"] = []
            for label, name, src, delay in inputs:
                source_end = src + s.length + handle - delay
                assert 0 <= src < source_end <= len(rows(name)), (s.name, source_end)
                d = rows(name)[src:source_end]
                if s.name not in ("brand", "inspect"):
                    assert all(v["mode"] == "LEVEL" and not v["dead"] and not v["hurt"] for v in d), (
                        s.name
                    )
                uses.append((name, src, source_end))
                shots["picture"].append(
                    {
                        "label": label,
                        "name": name,
                        "file": f"takes/{name}/film.mkv",
                        "state": f"takes/{name}/state.csv",
                        "at": s.start + delay,
                        "from_frame": src,
                        "end_exclusive": source_end,
                        "source_start_s": round(src / FPS, 6),
                        "source_end_s": round(source_end / FPS, 6),
                    }
                )
        edl.append(shots)
    for j, (a, lo, hi) in enumerate(uses):
        for other, start, end in uses[:j]:
            assert a != other or lo >= end or hi <= start, ((a, lo, hi), (other, start, end))
    assert {n for n, _, _ in uses} | {"dance"} == KEEP
    assert TAG == CREDIT + 454
    pacing = {
        "duration": TOTAL / FPS,
        "mean_shot_seconds": round(TOTAL / (len(cuts) + 1) / FPS, 3),
        "cuts_per_20s_peak": max(sum(l <= v < l + 20 * FPS for v in cuts) for l in cuts),
        "cuts": sorted(cuts),
    }
    print("pacing:", pacing)
    assert pacing["cuts_per_20s_peak"] < 10 and pacing["mean_shot_seconds"] > 2
    return {
        "title": THEATRE,
        "engine": ENGINE,
        "brand_base": BRAND,
        "frames": TOTAL,
        "fps": FPS,
        "frame_range": "zero based, half open",
        "pacing": pacing,
        "chapters": [
            {
                "frame": i,
                "name": n,
                "start_s": round(i / FPS, 6),
                "end_s": round(end / FPS, 6),
                "shots": [s.name for s in SHOT if i <= s.start < end],
            }
            for (i, n), end in zip(CHAPTERS, [v for v, _ in CHAPTERS[1:]] + [TOTAL])
        ],
        "shots": edl,
        "events": event_check(),
    }


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--inventory", action="store_true")
    opt = a.parse_args()
    names = sorted(f.stem for f in (ROOT / "inputs").glob("*.txt")) if opt.inventory else sorted(KEEP)
    takes = [take_info(n) for n in names]
    if opt.inventory:
        dump(
            "inventory.json",
            {
                "engine": ENGINE,
                "video": "FFV1 bgr0 at 60 fps",
                "stride": 1,
                "audio": "48 kHz stereo PCM, engine level music off, generated cues on",
                "character": "solo Sonic, native to each game",
                "entry": "Cold boot to Extras, Tractor Factor and the shed. No position or state injection.",
                "takes": takes,
            },
        )
    dump("edit-list.json", conform())
    chapters()
    subtitles()
    print(
        "Validated",
        len(takes),
        "cold takes,",
        len(KEEP),
        "in use. Frame totals",
        sum(t["source_frames"] for t in takes),
        TOTAL,
    )


if __name__ == "__main__":
    main()
