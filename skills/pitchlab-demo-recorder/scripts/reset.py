#!/usr/bin/env python3
"""Reset the demo to its before-state and VERIFY it worked. A take recorded against a dirty demo (a reset that
silently failed with "Connection is closed") fails actions or narrates the wrong state, so record.mjs refuses to
record unless this exits 0.

Config (recording.config.json):
  "reset_sql":        "CALL <DB>.APP.RESET_ALL_DEMO()"   (required to enable the check)
  "reset_expect":     "All demo scenarios reset"         (optional: text that must appear in the output)
  "snow_connection":  "DEMO"                             (optional: snow CLI connection name)
  "snow_bin":         "/opt/miniconda3/bin/snow"         (optional: snow CLI path; default: first on PATH)
Usage: python3 reset.py   -> prints RESET OK and exits 0, or RESET FAILED and exits 1 after 4 attempts.
"""
import json, os, shutil, subprocess, sys, time

# Every status line carries a wall-clock time and is flushed at once, so a slow step is
# distinguishable from a stuck one.
import builtins as _b, time as _t
def print(*a, **k):
    k.setdefault('flush', True)
    _b.print(_t.strftime('[%H:%M:%S]'), *a, **k)


cfg = json.load(open(os.path.join(os.getcwd(), "recording.config.json")))
sql = cfg.get("reset_sql")
if not sql:
    print("RESET SKIPPED: no reset_sql in recording.config.json")
    sys.exit(0)
snow = cfg.get("snow_bin") or shutil.which("snow") or "/opt/miniconda3/bin/snow"
cmd = [snow, "sql", "-q", sql] + (["-c", cfg["snow_connection"]] if cfg.get("snow_connection") else [])
expect = cfg.get("reset_expect")
last = ""
for attempt in range(1, 5):
    r = subprocess.run(cmd, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=300)
    last = (r.stdout + r.stderr).strip()
    ok = r.returncode == 0 and "Error" not in last and (not expect or expect in last)
    if ok:
        print(f"RESET OK (attempt {attempt})")
        sys.exit(0)
    print(f"  reset attempt {attempt} failed: {last.splitlines()[-2:] if last else r.returncode}", flush=True)
    time.sleep(5 * attempt)
print("Last output:\n" + last[-600:])
print("RESET FAILED after 4 attempts")
sys.exit(1)
