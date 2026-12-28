"""Writes the showcase's post copy: deliver/will-it-run.toml (campaign bonus format) and one .txt per platform."""
import json, sys
from pathlib import Path
out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
q = lambda s: json.dumps(s, ensure_ascii=False)
ASKED = "“Podrá correr doom?” Will it run Doom?\n\nSí. Y con Sonic."
# Only YouTube knows the handle, so only YouTube gets the @; elsewhere it could tag somebody else.
HOOK = "Redz-f3d asked on our YouTube channel: " + ASKED
YT_HOOK = "@Redz-f3d asked in our comments: " + ASKED
BODY = """*Will It Run?* is Doom as an OpenGGF mod. Bring a Doom WAD and it plays with its menus, map, saves and pad controls. The shareware WAD gives you the whole first episode.

Then add your Sonic ROMs, and every level turns into a Sonic zone. Zombies become Motobugs, imps become Coconuts and demons become Rhinobots. Two Mecha Sonics are waiting at the end. The more of the Sonic games you have, the more zones there are.

It's still Doom underneath, with the same maps, monsters and rules. One switch in the options takes you back, even in the middle of a level.

Doom's songs play on the Mega Drive's sound chips. The shotgun in the Sonic look is an old friend, too. Our first sound engine had a bug that sounded just like one, so we remade the noise and gave it the job.

The shareware WAD carries demos recorded in the 90s. They still play back in sync."""
STATUS = """Will It Run? comes in OpenGGF-universal-all-mods.jar, the OpenGGF 0.8 download with all our mods. It needs Java 25. The mod starts switched off, so turn it on under MODS and choose Apply. It comes with no Doom or Sonic data, so you'll need your own WAD and ROMs. No Doom WAD? Freedoom is free, and it works.

The video uses the shareware WAD. The E1M1, E1M2 and E1M8 scenes are scripted, with level and weapon cheats on."""
LINKS = "https://openggf.com/\nJoin the OpenGGF Discord for help and project news.\nhttps://openggf.com/discord"
LEGAL = "OpenGGF is a fan project with no connection to Sega or id Software, and it contains no game files. You'll need dumps of games you own."
plain = lambda s: s.replace("*", "")
short = "Redz-f3d on YouTube: “Podrá correr doom?” Will it run Doom?\n\nSí. Y con Sonic.\n\nWill It Run? is Doom as an OpenGGF mod. Add your Sonic ROMs and its levels turn into Sonic zones, with Rhinobots for demons. Bring your own Doom WAD. https://openggf.com/"
social = f"{HOOK}\n\n{plain(BODY)}\n\n{STATUS}"
tags = "#SonicTheHedgehog #Doom #Modding #RetroGaming"
TITLE = "Mod Showcase: Will It Run? | OpenGGF"
posts = {
 "x": (None, short), "bluesky": (None, short),
 "discord": (None, f"**Mod Showcase: Will It Run?**\n{HOOK}\n\n{BODY}\n\n{STATUS}\nhttps://openggf.com/"),
 "facebook": (None, f"{social}\n\n{LINKS}"),
 "youtube": (TITLE, f"{YT_HOOK}\n\n{BODY}\n\n---\n\n{STATUS}\n\n{LINKS}\n\n{LEGAL}\n\n#SonicTheHedgehog #Doom #OpenGGF"),
}
ALT = ("Sonic 2's Emerald Hill plays under a comment by @Redz-f3d: Podrá correr doom? Will it run Doom? A shotgun fires and the picture melts into Doom. A caption says SÍ. "
 "The same moment becomes Sonic 3's Angel Island, with Sonic seen from behind: Y CON SONIC. The title card reads WILL IT RUN? Mod Showcase. "
 "Doom's first level plays, then one of the WAD's own demos, captioned Recorded in the 90s, still in sync. Doom's songs play on Mega Drive sound chips. "
 "In Doom's options menu, Sonic look is switched on and the level around it becomes Green Hill. Clips follow of Chemical Plant with Motobugs, Angel Island with Rhinobots and Hydrocity with Coconuts, where a caption says the shotgun's sound is an old OpenGGF bug, then Lava Reef with Crabmeat. "
 "In the Death Egg, two Mecha Sonics hit Sonic, his rings scatter and he falls. Captions say DOOM RUNS. SONIC SHOULD HAVE. The end card reads OpenGGF 0.8, out now, openggf.com. "
 "Corner labels mark the scripted input with cheats and the recorded demos.")
L = {"x": 280, "bluesky": 300, "instagram": 2200, "tiktok": 2200, "discord": 2000}
t = [f'# Mod Showcase: Will It Run? Bonus film for 27 December 2026. Approved by Farrell on 24 December 2026. The runner does not read this folder.', 'date = "2026-12-27"', 'feature = "Mod Showcase: Will It Run?"', 'approved = true', 'approved_9x16 = true', 'approved_16x9 = true', "", "[media]",
     'landscape = "media/bonus-will-it-run/will-it-run-16x9.mp4"', 'portrait = "media/bonus-will-it-run/will-it-run-9x16.mp4"', f"alt = {q(ALT)}", ""]
for k, (ti, tx) in posts.items():
    n = len(tx) if k != "x" else len(tx.replace("https://openggf.com/", "x" * 23))
    if k in L: print(k, n, "of", L[k], "OK" if n <= L[k] else "TOO LONG")
    t += [f"[posts.{k}]"] + ([f"title = {q(ti)}"] if ti else []) + [f"text = {q(tx)}", ""]
    (out / f"{k}.txt").write_text((f"TITLE\n{ti}\n\n{'DESCRIPTION' if k == 'youtube' else 'TEXT'}\n" if ti else "") + tx + "\n")
(out / "will-it-run.toml").write_text("\n".join(t)); (out / "alt-text.txt").write_text(ALT + "\n"); print("alt", len(ALT))
import tomllib; tomllib.loads((out / "will-it-run.toml").read_text())
