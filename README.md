# PitchLab plugin

Three Cortex Code skills that take a PitchLab demo spec from PRD to recorded video.

| Skill | What it does | Say something like |
|---|---|---|
| `pitchlab-builder` | Builds a customer-branded React web app on Snowflake from a PitchLab PRD, plus business, expert and executive demo scripts | "Build this PRD" |
| `pitchlab-demo-recorder` | Records the app being clicked through and narrated, as an MP4 | "Record the expert script" |
| `pitchlab-slides-recorder` | Turns a PowerPoint deck into a narrated MP4 that reads the speaker notes aloud | "Make a narrated video of this deck" |

`skills/pitchlab-shared` holds helpers the three skills use (pronunciation rules, setup check). It is not a skill itself.

## Install

**From the Plugins Catalog (Snowflake colleagues):** in Cortex Code Desktop open Agent Settings > Plugins > **+** > **Add from Plugins Catalog**, and paste the `snow://skill_catalog/...` link you were sent.

**From GitHub (partners and anyone else):** in Cortex Code Desktop open Agent Settings > Plugins > **+** > **Add from GitHub**, and enter `sfc-gh-cfreestone/pitchlab`. With the Cortex Code CLI: `cortex plugin install sfc-gh-cfreestone/pitchlab`. Use **Sync** on the plugin (or `cortex plugin update pitchlab`) to get new versions.

**From a zip:**
1. Unzip so you have a folder called `pitchlab` (anywhere; `~/.snowflake/cortex/plugins/pitchlab` is a good place).
2. In Cortex Code Desktop open Agent Settings > Plugins > **+** > **Add Local Plugin**, and pick the `pitchlab` folder.
3. Check the three skills appear under Agent Settings > Skills.

## First run: tools it needs

Each skill checks for its tools as its first step and installs what is missing. The first run can take several minutes; after that the check takes a couple of seconds and prints `READY`.

| Tool | Used by | Installed how |
|---|---|---|
| Homebrew | all (to install the rest) | You install it: https://brew.sh (needs your Mac password) |
| Node.js | builder, demo recorder | Homebrew |
| ffmpeg | both recorders | Homebrew |
| Python tools (edge-tts, python-pptx, PyMuPDF) | both recorders | A private Python environment in `~/.snowflake/cortex/venvs/narrated-deck` |
| Snowflake CLI and a connection | builder, demo recorder | CLI installed if missing; you add the connection with `snow connection add` |
| Microsoft PowerPoint | slides recorder | Not installed for you. Without it, the check can install LibreOffice instead, or you can export the deck to PDF yourself |

To run the check up front, so the first real use is quick, ask Cortex Code to run:

```
python3 <path to pitchlab>/skills/pitchlab-shared/setup_check.py all
```

Add `--check-only` to report without installing, or `--with-libreoffice` if you do not have PowerPoint.

## Notes

- Narration uses Microsoft's online neural voices (edge-tts), so recording needs an internet connection.
- The demo recorder runs on macOS. The builder deploys to your own Snowflake account; you need a role that can create a database, warehouse and application service.
- Status lines are time-stamped, so a slow step can be told apart from a stuck one.
