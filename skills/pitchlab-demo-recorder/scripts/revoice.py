#!/usr/bin/env python3
"""Revoice changed beats of an already-recorded variant and check they still fit their recorded slots.
Usage: python3 revoice.py <variant>
1. Migrate old cache sidecars (text only) to the voice|text key where the spoken text is unchanged, so only
   beats whose spoken text changed are regenerated.
2. Run build_audio.py.
3. Compare each regenerated clip with its beat slot from timeline.json (end - start). Report overflows.
"""
import json, os, subprocess, sys

# Every status line carries a wall-clock time and is flushed at once, so a slow step is
# distinguishable from a stuck one.
import builtins as _b, time as _t
def print(*a, **k):
    k.setdefault('flush', True)
    _b.print(_t.strftime('[%H:%M:%S]'), *a, **k)


v = sys.argv[1]
out = os.path.join("out", v)
sys.argv = ["build_audio.py", v]
exec(open("build_audio.py").read().split("clips = []")[0])  # speakable, VOICE

steps = json.load(open(f"steps.{v}.json"))
old = {d["id"]: d for d in json.load(open(os.path.join(out, "durations.json")))}
changed = []
for s in steps:
    for b, beat in enumerate(s["beats"], 1):
        cid = f"s{s['step']:02d}_b{b:02d}"
        meta = os.path.join(out, cid + ".mp3.txt")
        spoken = speakable(beat["say"])
        prev = open(meta).read() if os.path.exists(meta) else ""
        prev_text = prev.split("|", 1)[1] if prev.startswith(VOICE + "|") else prev
        if prev_text == spoken:
            open(meta, "w").write(VOICE + "|" + spoken)
        else:
            changed.append(cid)
print(f"{len(changed)} beats change:", ", ".join(changed))
# Remember across runs (a TTS outage can stop build_audio part-way; regenerated sidecars then look unchanged)
mem = os.path.join(out, "revoice_changed.json")
changed = sorted(set(changed) | set(json.load(open(mem)) if os.path.exists(mem) else []))
json.dump(changed, open(mem, "w"))
old_path = os.path.join(out, "durations.pre_revoice.json")
if not os.path.exists(old_path):
    json.dump(list(old.values()), open(old_path, "w"))
old = {d["id"]: d for d in json.load(open(old_path))}

r = subprocess.run(["python3", "build_audio.py", v], stdin=subprocess.DEVNULL, capture_output=True, text=True)
if r.returncode:
    sys.exit(r.stdout[-800:] + r.stderr[-800:])
new = {d["id"]: d for d in json.load(open(os.path.join(out, "durations.json")))}
tl = json.load(open(os.path.join(out, "timeline.json")))
slot = {f"s{t['step']:02d}_b{t['beat']:02d}": t["end"] - t["start"] for t in tl["steps"]}
over = []
for cid in changed:
    d_old, d_new, sl = old[cid]["seconds"], new[cid]["seconds"], slot.get(cid, 0)
    flag = "OVERFLOW" if d_new > sl - 0.1 else "ok"
    if flag != "ok":
        over.append(cid)
    print(f"  {cid}: {d_old:.2f}s -> {d_new:.2f}s (slot {sl:.2f}s) {flag}")
print("overflows:", over or "none")
