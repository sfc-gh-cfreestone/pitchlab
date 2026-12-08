#!/usr/bin/env python3
"""Place each narration clip at its recorded beat start and encode the final MP4.
Run from the recording folder: python3 mux.py <variant> ["Title card subtitle"]  ->  <output_prefix>_<variant>.mp4
"""
import json, os, subprocess, sys

# Every status line carries a wall-clock time and is flushed at once, so a slow step is
# distinguishable from a stuck one.
import builtins as _b, time as _t
def print(*a, **k):
    k.setdefault('flush', True)
    _b.print(_t.strftime('[%H:%M:%S]'), *a, **k)


variant = sys.argv[1]
subtitle = sys.argv[2] if len(sys.argv) > 2 else f"{variant.replace('_', ' ').capitalize()} demo walkthrough"
here = os.getcwd()
scripts = os.path.dirname(os.path.abspath(__file__))
cfg = json.load(open(os.path.join(here, "recording.config.json")))
out = os.path.join(here, "out", variant)
tl = json.load(open(os.path.join(out, "timeline.json")))
tl["steps"] = [s for s in tl["steps"] if s.get("audio")]
trim = max(0.0, tl["steps"][0]["start"] - 0.5)  # drop warm-up page load
INTRO = 3.0
final = os.path.join(here, f"{cfg.get('output_prefix', 'demo')}_{variant}.mp4")

card = os.path.join(out, "intro.png")
subprocess.run(["node", os.path.join(scripts, "title_card.mjs"), cfg.get("title", "Demo"), subtitle, card,
                cfg.get("accent", "#8fb4ff")], check=True, stdin=subprocess.DEVNULL, cwd=here)

inputs = ["-ss", f"{trim:.2f}", "-i", tl["video"], "-loop", "1", "-t", f"{INTRO}", "-framerate", "30", "-i", card]
filters = []
for i, s in enumerate(tl["steps"]):
    inputs += ["-i", s["audio"]]
    delay = int((s["start"] - trim + INTRO) * 1000)
    filters.append(f"[{i+2}:a]adelay={delay}|{delay}[a{i}]")
mix = "".join(f"[a{i}]" for i in range(len(tl["steps"])))
filters.append(f"{mix}amix=inputs={len(tl['steps'])}:normalize=0[aout]")
filters.append("[1:v]scale=1920:1080,fps=30,setsar=1,format=yuv420p[intro]")
filters.append("[0:v]scale=1920:1080:flags=lanczos,fps=30,setsar=1,format=yuv420p[main]")
filters.append("[intro][main]concat=n=2:v=1:a=0[vout]")

cmd = ["ffmpeg", "-y", *inputs, "-filter_complex", ";".join(filters), "-map", "[vout]", "-map", "[aout]",
       "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-c:a", "aac", "-b:a", "160k", final]
r = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True)
if r.returncode:
    sys.exit(r.stderr[-1500:])
print(final)
