#!/usr/bin/env python3
"""Synthesise narration with edge-tts, one clip per beat of steps.<variant>.json (each beat: {say, actions}),
so speech can be synchronised with the clicks it describes.
Run from the recording folder: python3 build_audio.py <variant>   ->  out/<variant>/<id>.mp3 + durations.json
Voice and extra pronunciations come from recording.config.json ("voice", "pronounce": [[regex, replacement], ...]).
"""
import html, json, os, re, shutil, subprocess, sys, time

# edge-tts command: on PATH, else the shared venv that setup_check.py creates for both recorders.
EDGE_TTS = shutil.which("edge-tts") or os.path.expanduser("~/.snowflake/cortex/venvs/narrated-deck/bin/edge-tts")
if not os.path.exists(EDGE_TTS) and not shutil.which(EDGE_TTS):
    sys.exit(f"edge-tts not found: run python3 <skills folder>/pitchlab-shared/setup_check.py demo")

here = os.getcwd()
cfg = json.load(open(os.path.join(here, "recording.config.json")))
variant = sys.argv[1]
# Per-variant voice override, e.g. "voices": {"business_v3": "en-IE-ConnorNeural"}
VOICE = cfg.get("voices", {}).get(variant) or cfg.get("voice", "en-US-AndrewMultilingualNeural")
# Speaking rate passed to edge-tts (e.g. "+10%"). Default +10%: natural for demo narration. Per-variant override
# via "rates": {"<variant>": "+0%"}. Part of the cache key, so changing it regenerates the clips.
RATE = cfg.get("rates", {}).get(variant) or cfg.get("rate", "+10%")
out = os.path.join(here, "out", variant)
os.makedirs(out, exist_ok=True)


# Pronunciation rules and the rewrite live in the shared module used by both narration skills
# (../../pitchlab-shared/pronunciation.py). Project-specific rules go in the config.
def _find_skills():
    """Folder holding the PitchLab skills. This script is also copied into project recording/ folders, so look in order:
    $PITCHLAB_SKILLS, a .pitchlab_skills marker written by the copy step, this file's own skill folder, then the classic location."""
    here = os.path.dirname(os.path.abspath(__file__))
    marker = os.path.join(here, ".pitchlab_skills")
    for c in (os.environ.get("PITCHLAB_SKILLS"),
              open(marker).read().strip() if os.path.exists(marker) else None,
              os.path.dirname(os.path.dirname(here)),
              os.path.expanduser("~/.snowflake/cortex/plugins/pitchlab/skills"),
              os.path.expanduser("~/.snowflake/cortex/skills")):
        if c and os.path.isfile(os.path.join(c, "pitchlab-shared", "pronunciation.py")):
            return os.path.abspath(c)
    sys.exit("PitchLab skills not found: set PITCHLAB_SKILLS to the folder that contains pitchlab-shared")


_SKILLS = _find_skills()
sys.path.insert(0, os.path.join(_SKILLS, "pitchlab-shared"))
import pronunciation  # noqa: E402

# Every status line carries a wall-clock time and is flushed at once, so a slow step is
# distinguishable from a stuck one.
import builtins as _b, time as _t
def print(*a, **k):
    k.setdefault('flush', True)
    _b.print(_t.strftime('[%H:%M:%S]'), *a, **k)


PRONOUNCE = [(p, r) for p, r in cfg.get("pronounce", [])]
# Narration language picks the built-in rewrites (numbers, currency, ranges): config "language", else the voice's.
LANG = cfg.get("language") or pronunciation.lang_of(VOICE)


def speakable(s):
    return pronunciation.speakable(s, PRONOUNCE, LANG)


clips = []  # (id, step, beat, text)
steps = json.load(open(os.path.join(here, f"steps.{variant}.json")))
for s in steps:
    for b, beat in enumerate(s.get("beats") or [{"say": s.get("say", "")}], 1):
        clips.append((f"s{s['step']:02d}_b{b:02d}", s["step"], b, beat["say"]))

durations = []


def seconds(path):
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                                capture_output=True, text=True, check=True).stdout.strip())


for cid, step, beat, text in clips:
    mp3 = os.path.join(out, f"{cid}.mp3")
    spoken = speakable(text)
    meta = mp3 + ".txt"
    key = VOICE + ("" if RATE in ("+0%", "0%") else "@" + RATE) + "|" + spoken  # cache key includes the voice, so a voice change regenerates every clip
    fresh = os.path.exists(mp3) and os.path.getsize(mp3) > 1000 and os.path.exists(meta) and open(meta).read() == key
    for attempt in range(0 if fresh else 8):  # the TTS service intermittently returns no audio
        r = subprocess.run([EDGE_TTS, "--voice", VOICE, f"--rate={RATE}", "--text", spoken, "--write-media", mp3],
                           stdin=subprocess.DEVNULL, capture_output=True, timeout=180)
        # size check alone misses truncated clips (seen: 0.2 s for a 56-word sentence), so also require ~0.25 s/word
        if r.returncode == 0 and os.path.getsize(mp3) > 1000 and seconds(mp3) >= 0.22 * len(spoken.split()):
            open(meta, "w").write(key)
            break
        time.sleep(5 + attempt * 5)
    else:
        if not fresh:
            sys.exit(f"TTS failed for {cid}: {r.stderr.decode()[-300:]}")
    d = seconds(mp3)
    durations.append({"id": cid, "step": step, "beat": beat, "file": mp3, "seconds": round(float(d), 2), "text": text})
    print(f"{cid}: {float(d):.1f}s")

json.dump(durations, open(os.path.join(out, "durations.json"), "w"), indent=2)
print("total", round(sum(x["seconds"] for x in durations), 1), "s")
