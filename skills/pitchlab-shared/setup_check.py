#!/usr/bin/env python3
"""Check (and install) what the PitchLab skills need.

Usage:
  python3 <skills folder>/pitchlab-shared/setup_check.py <slides|demo|builder|all> [--check-only] [--with-libreoffice]

Default: installs anything missing that can be installed safely without a password
(Homebrew packages, the shared Python venv and its packages, Snowflake CLI in its own venv).
--check-only    report only, change nothing.
--with-libreoffice  also install LibreOffice (about 700 MB) when PowerPoint is not installed,
                    so the slides recorder can export PNGs without PowerPoint.
Exit code 0 when everything needed is ready, 1 when something still needs the user.
"""
import os, shutil, subprocess, sys

# Every status line carries a wall-clock time and is flushed at once, so a slow step is
# distinguishable from a stuck one.
import builtins as _b, time as _t
def print(*a, **k):
    k.setdefault('flush', True)
    _b.print(_t.strftime('[%H:%M:%S]'), *a, **k)


HOME = os.path.expanduser("~")
VENV = os.path.join(HOME, ".snowflake/cortex/venvs/narrated-deck")        # shared by both recorders
VPY = os.path.join(VENV, "bin/python")
VPIP = [VPY, "-m", "pip", "install", "--quiet", "--disable-pip-version-check"]
VENV_PKGS = {"edge_tts": "edge-tts", "pptx": "python-pptx", "pymupdf": "pymupdf"}
SNOW_VENV = os.path.join(HOME, ".snowflake/cortex/venvs/snowcli")
POWERPOINT = "/Applications/Microsoft PowerPoint.app"

args = [a for a in sys.argv[1:] if not a.startswith("--")]
target = args[0] if args else "all"
CHECK_ONLY = "--check-only" in sys.argv
WITH_LO = "--with-libreoffice" in sys.argv
NEEDS = {
    "slides": {"ffmpeg", "venv", "renderer"},
    "demo": {"ffmpeg", "venv", "node", "snow"},
    "builder": {"node", "snow"},
}
need = set().union(*NEEDS.values()) if target == "all" else NEEDS.get(target)
if need is None:
    sys.exit(f"unknown target {target!r}; use slides, demo, builder or all")

rows, todo = [], []


def run(cmd, timeout=1800):
    print("  $", " ".join(cmd), flush=True)
    try:
        return subprocess.run(cmd, stdin=subprocess.DEVNULL, timeout=timeout,
                              env=dict(os.environ, HOMEBREW_NO_AUTO_UPDATE="1", NONINTERACTIVE="1")).returncode == 0
    except (subprocess.TimeoutExpired, FileNotFoundError):
        return False


def ok(name, detail):
    rows.append(("OK", name, detail))


def missing(name, fix):
    rows.append(("MISSING", name, fix)); todo.append(fix)


brew = shutil.which("brew") or next((p for p in ("/opt/homebrew/bin/brew", "/usr/local/bin/brew") if os.path.exists(p)), None)
BREW_HINT = 'install Homebrew first (needs your password): /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"'


def brew_install(name, pkgs, probe, cask=False):
    if all(shutil.which(p) for p in probe):
        return ok(name, shutil.which(probe[0]))
    if CHECK_ONLY:
        return missing(name, f"brew install {'--cask ' if cask else ''}{' '.join(pkgs)}")
    if not brew:
        return missing(name, BREW_HINT + f", then brew install {' '.join(pkgs)}")
    run([brew, "install"] + (["--cask"] if cask else []) + pkgs)
    if all(shutil.which(p) for p in probe):
        ok(name, "installed " + shutil.which(probe[0]))
    else:
        missing(name, f"brew install {' '.join(pkgs)} failed; run it in a terminal to see why")


# ---- ffmpeg / ffprobe
if "ffmpeg" in need:
    brew_install("ffmpeg + ffprobe", ["ffmpeg"], ["ffmpeg", "ffprobe"])

# ---- Node.js (npm, npx): demo recorder (Playwright) and builder (Next.js)
if "node" in need:
    brew_install("Node.js (npm, npx)", ["node"], ["node", "npm", "npx"])

# ---- shared Python venv: edge-tts (both recorders), python-pptx + pymupdf (slides recorder)
if "venv" in need:
    def venv_missing():
        if not os.path.exists(VPY):
            return list(VENV_PKGS.values())
        r = subprocess.run([VPY, "-c", "import importlib.util,sys; print(' '.join(m for m in sys.argv[1:] if importlib.util.find_spec(m) is None))"]
                           + list(VENV_PKGS), capture_output=True, text=True)
        return [VENV_PKGS[m] for m in r.stdout.split()]
    miss = venv_missing()
    if miss and not CHECK_ONLY:
        if not os.path.exists(VPY):
            py = shutil.which("python3")
            if not py:
                missing("Python venv", "python3 not found: install it with brew install python, then rerun")
            else:
                run([py, "-m", "venv", VENV])
        if os.path.exists(VPY):
            run(VPIP + ["--upgrade", "pip"], timeout=600)
            run(VPIP + list(VENV_PKGS.values()), timeout=1800)
        miss = venv_missing()
    if miss:
        missing("Python venv " + VENV, f"python3 -m venv {VENV} && {VPY} -m pip install " + " ".join(VENV_PKGS.values()))
    else:
        ok("Python venv (edge-tts, python-pptx, pymupdf)", VENV)
        if not shutil.which("edge-tts"):
            rows.append(("NOTE", "edge-tts command", f"not on PATH; the demo recorder uses {VENV}/bin/edge-tts directly"))

# ---- Snowflake CLI (demo reset, builder deploy)
if "snow" in need:
    snow = shutil.which("snow") or next((p for p in ("/opt/miniconda3/bin/snow", os.path.join(SNOW_VENV, "bin/snow")) if os.path.exists(p)), None)
    if not snow and not CHECK_ONLY:
        py = shutil.which("python3")
        if py and run([py, "-m", "venv", SNOW_VENV]):
            run([os.path.join(SNOW_VENV, "bin/python"), "-m", "pip", "install", "--quiet", "snowflake-cli"], timeout=1800)
        cand = os.path.join(SNOW_VENV, "bin/snow")
        snow = cand if os.path.exists(cand) else None
    if snow:
        ok("Snowflake CLI (snow)", snow)
        r = subprocess.run([snow, "connection", "list", "--format", "json"], capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=120)
        if r.returncode != 0 or r.stdout.strip() in ("", "[]"):
            missing("Snowflake CLI connection", f"add one (interactive): {snow} connection add")
        if not shutil.which("snow"):
            rows.append(("NOTE", "snow on PATH", f"not on PATH; use {snow} (or set \"snow_bin\" in the demo recorder's recording.config.json)"))
    else:
        missing("Snowflake CLI (snow)", f"python3 -m venv {SNOW_VENV} && {SNOW_VENV}/bin/pip install snowflake-cli")

# ---- slide renderer: PowerPoint, else LibreOffice, else a PDF the user exports
if "renderer" in need:
    soffice = shutil.which("soffice") or ("/Applications/LibreOffice.app/Contents/MacOS/soffice" if os.path.exists("/Applications/LibreOffice.app") else None)
    if os.path.exists(POWERPOINT):
        ok("Slide export", "Microsoft PowerPoint (best fidelity)")
    elif soffice:
        ok("Slide export", f"LibreOffice ({soffice}); fonts and some effects may render slightly differently from PowerPoint")
    elif WITH_LO and not CHECK_ONLY and brew:
        run([brew, "install", "--cask", "libreoffice"], timeout=3600)
        if os.path.exists("/Applications/LibreOffice.app"):
            ok("Slide export", "installed LibreOffice")
        else:
            missing("Slide export", "brew install --cask libreoffice failed")
    else:
        missing("Slide export (no PowerPoint)",
                "either rerun with --with-libreoffice (installs LibreOffice, ~700 MB, used headless), "
                "or export the deck to PDF yourself (Keynote: File > Export To > PDF; Google Slides: File > Download > PDF) "
                "and pass the .pdf to export_pngs.sh instead of the .pptx")

w = max(len(r[1]) for r in rows) if rows else 10
print(f"\nSetup check for: {target}")
for st, nm, d in rows:
    print(f"  {st:8} {nm.ljust(w)}  {d}")
if todo:
    print("\nStill needed (ask the user to run these, or rerun this script without --check-only):")
    for t in todo:
        print("  -", t)
    sys.exit(1)
print("\nREADY")
