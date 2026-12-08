#!/usr/bin/env python3
"""Pronunciation audit: flag every word in a steps file that a TTS voice may mispronounce, BEFORE making audio.
Run from the recording folder: python3 pronunciation_audit.py <variant>   ->  out/<variant>/pronunciation_audit.md

It applies the same rules as build_audio.py (built-in + recording.config.json "pronounce"), then reports, in context:
  1. HETERONYMS   - same spelling, two pronunciations (read red/reed, live liv/lyve, lead, close, record ...)
  2. ACRONYMS     - ALL-CAPS tokens: spelled out (N-C-R) or said as a word (CAPA)? Unknown ones need a decision
  3. CODES/IDS    - alphanumeric IDs (RFQ-2026-0847, CNC-07, Ti-6Al-4V) that are read awkwardly
  4. SYMBOLS/UNITS - characters and units the voice may skip or misread (/, %, x, mm, µm, ⌀, °, #, @, ~, ...)
  5. NAMES        - capitalised non-dictionary words (people, places, brands) worth a listen
Every flagged item must be resolved: either add a context-specific rule to "pronounce" in the config, or mark it
OK in "pronounce_ok" (list of exact tokens). Re-run until "Unresolved: 0".
The rules and checks are shared with pitchlab-slides-recorder (../../pitchlab-shared/pronunciation.py).
"""
import json, os, sys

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


here = os.getcwd()
variant = sys.argv[1]
cfg = json.load(open(os.path.join(here, "recording.config.json")))
rules = [(p, r) for p, r in cfg.get("pronounce", [])]
voice = cfg.get("voices", {}).get(variant) or cfg.get("voice", "en-US-AndrewMultilingualNeural")
lang = cfg.get("language") or pronunciation.lang_of(voice)

steps = json.load(open(os.path.join(here, f"steps.{variant}.json")))
units = [(f"s{s['step']:02d}_b{b:02d}", beat["say"]) for s in steps for b, beat in enumerate(s.get("beats") or [], 1)]
rows = pronunciation.audit(units, rules, cfg.get("pronounce_ok", []), lang=lang)

out = os.path.join(here, "out", variant)
os.makedirs(out, exist_ok=True)
report = os.path.join(out, "pronunciation_audit.md")
pronunciation.write_report(rows, report, variant,
                           "Resolve each row: add a context-specific respelling to `pronounce` in recording.config.json, "
                           "or add the token to `pronounce_ok` if the voice already says it right.")
print(pronunciation.summary(rows))
print("report:", report)
