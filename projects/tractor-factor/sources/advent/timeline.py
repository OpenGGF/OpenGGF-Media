"""OpenGGF • Tractor Factor — Roadworthy?  /  An Advent bonus, 60 frames a second.

Can Sonic get a tractor through a safety inspection? Start with the packing
label lying through its teeth. Show Tails servicing the thing on the move.
Offer the viewer a sensible part and fit the duck. Then use a proper two-run
spike test, four windows into a single tour and a steadily receding field to
earn the punchline. The sign, the scorecard and the inspector each get a say.

One presentation clock drives both pictures, controller lights and native
sound. All driving is cold-start input. The shed model is from the first
film's product shoot. No replacement gameplay, no new character animation.
The calendar's mod showcases set the bands, italic type, button readout and
legibility. Keep the mobile compositions self-contained. Let the actual score
card deliver the verdict before we cut the music for the second opinion.

Origin: the Roadworthy? signpost edit and the OpenGGF Advent mod showcases.
Local media is required. Frame ranges are zero-based, start in, end out.
"""

import csv
import json
import math
import os
from dataclasses import asdict, dataclass
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEST = Path(os.environ["DEST"])
TAKES = DEST / "captures"
OUT = DEST / "delivery"
ROAD = Path(os.environ["ROAD"])
WORK = Path(os.environ["WORK"]) / "frames"
FPS = 60
HZ = 48000
SPF = HZ // FPS
# The same measured 24-tick beat as the original Hill Top performance.
PERIOD = 24 * 256 / 190
ENGINE = "cacc2e9fb260593d00c3b1c987eb8fd5d7d90448"
JAR_SHA = "72eb98e378cebff18e2b3dae9cf3ae20df232cc0528b1e8d717848f5766e4f2f"


def b(n):
    return round(PERIOD * n)


@dataclass(frozen=True)
class Shot:
    start: int
    key: str
    take: str
    first: int
    line: str
    purpose: str
    cut: str = "cut"

    @property
    def stop(self):
        return ENDS[self.key]

    @property
    def length(self):
        return self.stop - self.start

    def source(self, f):
        return f - self.start + self.first


# The second run into the spikes follows exactly one beat pair later. Show
# the spill first. Both clocks stay live through the second impact.
SPIKES = [("unarmed", 674), ("power", 612)]
TOUR = [
    ("SONIC 1", "spring", 1626),
    ("SONIC 2", "factory", 452),
    ("SONIC 3 & KNUCKLES", "grove", 408),
    ("SONIC CD", "stars", 404),
]
INSPECTION = b(92)
RETEST = INSPECTION + 183
EXIT = b(102.5)
TOTAL = b(111)
FADE = 22
LATCH = [b((i + 1) * 0.5) for i in range(6)]
STAMP = b(4)
SHOTS = [
    Shot(0, "intro", "", 0, "", "Unnumbered bonus. Replace the door grid with the moving shed model."),
    Shot(
        b(6),
        "loop",
        "bare",
        2124,
        "THIS WAY UP",
        "Mount the packing label to the measured ground angle through Emerald Hill.",
        "peel",
    ),
    Shot(
        b(14),
        "service",
        "palm",
        438,
        "FIRST SERVICE AT 5 RINGS",
        "Show all five pickups through the spanner, first upgrade and thumbs-up in Palmtree Panic.",
        "bands",
    ),
    Shot(
        b(24),
        "horn",
        "quack",
        1681,
        "TEST THE HORN",
        "Stop on the actual choice between the disco biscuit and the emergency duck. Leave the first quack alone.",
    ),
    Shot(
        b(34),
        "parts",
        "",
        0,
        "64 BUILDS",
        "Six binary choices. Each clunk adds a part to the original shed preview. Stamp the warranty.",
        "bands",
    ),
    Shot(
        b(43),
        "spikes",
        "",
        0,
        "SPIKE TEST",
        "Compare two drives at the same rows in Angel Island. State counts destroyed spike objects.",
        "bands",
    ),
    Shot(
        b(53),
        "tour",
        "",
        0,
        "4 GAMES     87 STOPS",
        "The World Tour with all four games present. Four live cameras, one sound source.",
        "bands",
    ),
    Shot(
        b(61),
        "snow",
        "chalet",
        409,
        "STAY IN THE FIELD",
        "IceCap is not a field. Carry the instruction over the cut to Sky Chase.",
        "bands",
    ),
    Shot(b(67), "wing", "plane", 430, "STAY IN THE FIELD", "Reveal what the wheels are resting on."),
    Shot(b(73), "space", "vacuum", 844, "THE FIELD", "Point back at the field from The Doomsday."),
    Shot(
        b(80),
        "finish",
        "spring",
        2362,
        "ROADWORTHY?",
        "Keep the whole approach. Cut in on the signpost and back out for the game’s own answer.",
        "bands",
    ),
    Shot(
        INSPECTION,
        "inspect",
        "spring",
        3146,
        "",
        "Yield the floor to Knuckles, including the two flat honks.",
    ),
    Shot(
        RETEST,
        "retest",
        "spring",
        3573,
        "RETEST",
        "The same run in Act 2. Show the empty level-one gauge and bare tractor.",
    ),
    Shot(
        EXIT,
        "exit",
        "",
        0,
        "0.8  BUNDLED MOD  openggf.com",
        "One wheel escapes into the end card.",
        "peel",
    ),
]
BY_KEY = {s.key: s for s in SHOTS}
ENDS = {s.key: e for s, e in zip(SHOTS, [q.start for q in SHOTS[1:]] + [TOTAL], strict=True)}
CHAPTERS = [
    ("intro", "Tractor Factor"),
    ("loop", "This way up"),
    ("service", "Ring for service"),
    ("horn", "Test the horn"),
    ("parts", "Optional extras"),
    ("spikes", "Spike test"),
    ("tour", "World Tour"),
    ("snow", "Stay in the field"),
    ("finish", "Roadworthy?"),
    ("inspect", "A second opinion"),
    ("exit", "OpenGGF 0.8"),
]
# Use whole scenes only, no frames from outside the selected source ranges.
HANDLES = {
    s.key: (14 if n + 1 < len(SHOTS) and SHOTS[n + 1].cut != "cut" else 0) for n, s in enumerate(SHOTS)
}
# These are text holds, not a minimum on a native gameplay event.
HOLDS = [
    ("loop", 8, 177, "THIS WAY UP"),
    ("service", 17, -8, "FIRST SERVICE AT 5 RINGS"),
    ("horn", 12, -8, "TEST THE HORN"),
    ("parts", 18, -8, "64 BUILDS"),
    ("parts", STAMP + 9, -4, "WARRANTY VOID"),
    ("spikes", 18, -8, "SPIKE TEST  COAST  HOLD X TO BOOST  SPIKES BROKEN"),
    ("tour", 18, -8, "4 GAMES     87 STOPS"),
    ("snow", 17, -4, "STAY IN THE FIELD"),
    ("space", 22, -10, "THE FIELD"),
    ("finish", 17, -FADE, "ROADWORTHY?"),
    ("inspect", 21, -8, "SECOND OPINION"),
    ("retest", 15, -8, "RETEST"),
    ("exit", 22, -FADE, "0.8  BUNDLED MOD  openggf.com"),
]


def shot(f):
    assert 0 <= f < TOTAL
    return next(s for s in reversed(SHOTS) if f >= s.start)


def clips(s):
    if s.key == "tour":
        return [(k, a) for _, k, a in TOUR]
    if s.key == "spikes":
        return SPIKES
    return [(s.take, s.first)] if s.take else []


@lru_cache(None)
def rows(name):
    with open(TAKES / name / "state.csv", newline="") as stream:
        return [
            {k: (v if k in ("page", "mode", "area", "stage") else int(v)) for k, v in r.items()}
            for r in csv.DictReader(stream)
        ]


def ranges():
    result = {}
    for s in SHOTS:
        for name, i in clips(s):
            a, z = result.get(name, (i, i))
            result[name] = min(a, i), max(z, i + s.length + HANDLES[s.key])
    return result


def guards():
    assert len(BY_KEY) == len(SHOTS) and SHOTS[0].start == 0 and TOTAL < 60 * FPS
    assert RETEST - INSPECTION == 183
    for s in SHOTS:
        assert s.length > 0
        for name, a in clips(s):
            q = rows(name)
            assert 0 <= a < a + s.length + HANDLES[s.key] <= len(q), (name, a, s.length, len(q))
            part = q[a : a + s.length + HANDLES[s.key]]
            assert all(r["page"] == ("INSPECTION" if s.key == "inspect" else "DRIVING") for r in part), (
                s.key
            )
            if s.key != "inspect":
                assert all(r["mode"] == "LEVEL" and not r["dead"] for r in part), s.key
    for k, start, end, label in HOLDS:
        s = BY_KEY[k]
        stop = (s.length + end) if end < 0 else end
        if k == "snow":
            stop += BY_KEY["wing"].length
        n = len(" ".join(label.split()))
        budget = 90 + 4 * n
        assert stop - start >= budget and stop - start >= 5 * n, (k, label, budget, stop - start)
        assert (stop - start if k == "exit" else s.length) >= b(math.ceil(budget / PERIOD)), (k, label)
    assert rows("palm")[615]["visit"] == 0 and rows("palm")[615]["rings"] == 5
    assert rows("palm")[652]["installed"] == 1
    assert rows("quack")[1788]["cover"] and rows("quack")[1926]["installed"] == 3
    assert rows("spring")[3200]["inspection"] == 55 and rows("spring")[3573]["act"] == 1
    assert rows("spring")[3573]["installed"] == 0 and rows("spring")[3573]["rings"] == 0
    for take, end in [("power", 2), ("lift", 1), ("unarmed", 0)]:
        q = rows(take)
        assert q[777]["rings"] == 25 and q[870]["hits"] == end
        assert q[803]["rings"] == (0 if not end else 25)
        assert all(
            q[i]["firing"] > 0 for i in range(1, len(q)) if q[i]["hits"] > max(0, q[i - 1]["hits"])
        )
    assert [(r["frame"], r["hits"]) for r in rows("power") if r["frame"] in (794, 795, 805, 806)] == [
        (794, 0),
        (795, 1),
        (805, 1),
        (806, 2),
    ]


def manifest():
    guards()
    m = {
        "title": "Tractor Factor • Roadworthy?",
        "fades": {
            "out_to_inspection": [INSPECTION - 21, INSPECTION + 1],
            "in_to_inspection": [INSPECTION, INSPECTION + 22],
            "exit": [TOTAL - 22, TOTAL],
        },
        "engine": ENGINE,
        "jar_sha256": JAR_SHA,
        "fps": FPS,
        "frames": TOTAL,
        "duration_seconds": TOTAL / FPS,
        "range": "zero-based [first, end) at 60 Hz",
        "chapters": [],
        "edit": [],
        "holds": HOLDS,
        "events": {
            "service": [615, 652, 662],
            "horn": [1755, 1788, 1914, 1926, 1949],
            "spikes": {"unarmed": [803], "power": [795, 806]},
            "finish": [2421, 2631, 2640],
            "inspect": [3200],
            "retest": [3573],
        },
    }
    lines = [";FFMETADATA1", "title=Tractor Factor • Roadworthy? | OpenGGF", "artist=OpenGGF"]
    for i, (k, name) in enumerate(CHAPTERS):
        start = BY_KEY[k].start
        end = BY_KEY[CHAPTERS[i + 1][0]].start if i + 1 < len(CHAPTERS) else TOTAL
        m["chapters"].append({"name": name, "start": start, "end": end})
        lines += ["[CHAPTER]", "TIMEBASE=1/60", f"START={start}", f"END={end}", "title=" + name]
    for s in SHOTS:
        d = asdict(s)
        d.update(
            end=s.stop,
            frames=s.length,
            intervals=[
                {"take": n, "first": i, "end": i + s.length, "tail": HANDLES[s.key]} for n, i in clips(s)
            ],
        )
        m["edit"].append(d)
    (HERE / "edit-list.json").write_text(json.dumps(m, indent=2, ensure_ascii=False) + "\n")
    (HERE / "chapters.ffmeta").write_text("\n".join(lines) + "\n")
    print([(s.key, s.start, s.length) for s in SHOTS], TOTAL / FPS)


if __name__ == "__main__":
    manifest()
