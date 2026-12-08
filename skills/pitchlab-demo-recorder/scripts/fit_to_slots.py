#!/usr/bin/env python3
"""Revoice an already-recorded take in a new voice WITHOUT re-recording the screen.
Usage (from the recording folder): python3 fit_to_slots.py <recorded_variant> <new_variant>
  1. Copies steps.<recorded>.json -> steps.<new>.json (same sentences, same beats).
  2. Runs build_audio.py <new> (set the voice first: "voices": {"<new>": "<voice>"} in recording.config.json).
  3. Fits each clip into the slot its beat occupied in the recorded take (end - start, less a 0.15 s margin):
     clips that are too long are sped up with ffmpeg atempo, at most MAX_TEMPO (about 10%, not noticeable).
  4. Writes out/<new>/timeline.json reusing the recorded video and beat start times, so mux.py <new> just works.
Prints any beat that still cannot fit (re-record those, or shorten the sentence).
"""
import json, os, shutil, subprocess, sys

# Every status line carries a wall-clock time and is flushed at once, so a slow step is
# distinguishable from a stuck one.
import builtins as _b, time as _t
def print(*a, **k):
    k.setdefault('flush', True)
    _b.print(_t.strftime('[%H:%M:%S]'), *a, **k)


MAX_TEMPO = 1.10
MARGIN = 0.15
src, new = sys.argv[1], sys.argv[2]
shutil.copy(f"steps.{src}.json", f"steps.{new}.json")
r = subprocess.run(["python3", "build_audio.py", new], stdin=subprocess.DEVNULL, capture_output=True, text=True)
if r.returncode:
    sys.exit("build_audio failed (re-run to resume; cached clips are kept):\n" + (r.stdout + r.stderr)[-800:])

tl = json.load(open(os.path.join("out", src, "timeline.json")))
dur = {(d["step"], d["beat"]): d for d in json.load(open(os.path.join("out", new, "durations.json")))}
fitdir = os.path.join("out", new, "fitted")
os.makedirs(fitdir, exist_ok=True)
steps_out, sped, unfit = [], [], []
for t in tl["steps"]:
    d = dur.get((t["step"], t["beat"]))
    if not d:
        continue
    allowed = (t["end"] - t["start"]) - MARGIN
    clip = d["file"]
    if d["seconds"] > allowed:
        # First trim the voice's leading/trailing silence (often 0.2-0.4 s), then speed up only what's left over
        trimmed = os.path.join(fitdir, "trim_" + os.path.basename(d["file"]))
        sil = "silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.05"
        subprocess.run(["ffmpeg", "-y", "-i", d["file"], "-af", f"{sil},areverse,{sil},areverse", trimmed],
                       stdin=subprocess.DEVNULL, capture_output=True, check=True)
        secs = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                     trimmed], capture_output=True, text=True).stdout.strip())
        clip = trimmed
        if secs <= allowed:
            steps_out.append({**t, "audio": os.path.abspath(clip)})
            sped.append((d["id"], 1.0))
            continue
        tempo = secs / allowed
        if tempo > MAX_TEMPO:
            unfit.append((d["id"], round(secs, 2), round(allowed, 2)))
            tempo = MAX_TEMPO
        clip = os.path.join(fitdir, os.path.basename(d["file"]))
        subprocess.run(["ffmpeg", "-y", "-i", trimmed, "-filter:a", f"atempo={tempo:.4f}", clip],
                       stdin=subprocess.DEVNULL, capture_output=True, check=True)
        sped.append((d["id"], round(tempo, 3)))
    steps_out.append({**t, "audio": os.path.abspath(clip)})

json.dump({**tl, "steps": steps_out, "revoiced_from": src}, open(os.path.join("out", new, "timeline.json"), "w"), indent=2)
total = sum(x["seconds"] for x in dur.values())
print(f"{len(steps_out)} beats placed; narration {total:.0f}s; sped up {len(sped)} clips "
      f"(max x{max([s[1] for s in sped], default=1):.3f}); cannot fit: {len(unfit)}")
for u in unfit:
    print("  UNFIT", u)
