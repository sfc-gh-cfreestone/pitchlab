---
name: pitchlab-demo-recorder
description: "Turn your demo into a narrated MP4 video."
---

# PitchLab Recorder

> **Paths:** `$SKILL_DIR` below is the base directory shown when this skill loads ("Base directory for this skill: ..."). The shared helpers are in `$SKILL_DIR/../pitchlab-shared/`. This works whether the skill is installed on its own, from the catalog or inside the pitchlab plugin.

Record a narrated screencam MP4 of a PitchLab-built app (from the pitchlab-builder skill), driven by one of its demo scripts. A Playwright browser clicks through the deployed app with a visible fake mouse cursor and click ripple. An edge-tts voice reads the script's SAY text, and **each sentence starts at the moment the cursor starts moving to the thing it describes**. ffmpeg then produces a 1080p H.264/AAC MP4 with a title card.

Proven on full customer demos: executive (about 3 min), business (11-15 min) and expert (11-18 min) videos, all with zero failed clicks after selector fixes.

## RELIABILITY RULES (read first)

1. **Never wait silently.** Recording takes as long as the video (5-20 min). Before each long command, tell the user the expected time. Use `timeout_ms` 2400000-3600000 for record, 900000 for audio and mux. Every script line is timestamped `[HH:MM:SS]`; run long steps in the background with output to a log, and in every progress update give the current time (`date +%H:%M:%S`) and the latest log line, so the user can tell slow (edge-tts retries) from stuck.
2. **No interactive commands.** Close stdin (`< /dev/null`) on every command. The only interactive step is the user's browser sign-in (`--login`), started with `run_in_background: true`, and confirmed via `ask_user_question`.
3. **Never write heredocs or use `!` inside double quotes** in this zsh tool (it hangs or errors with "event not found"). Write helper scripts to files with the write tool.
4. **Reset demo state before and after every take** (for PitchLab apps: `CALL <DB>.APP.RESET_ALL_DEMO()`). A take changes data (quotes submitted, CAPAs raised).

## Invocation

User provides a demo script (e.g. `demo_scripts/demo_script_business.html`) or asks "record the expert script", "make an MP4 of the demo".

## Inputs

| Input | Where | Notes |
|---|---|---|
| Demo script HTML | `<app>/demo_scripts/demo_script_<variant>.html` | `demo-step` blocks with `screen-action` (ON SCREEN + [CLICK]/[SELECT] cues) and `narration` (SAY) |
| App source | `<app>/app/**`, `<app>/components/**` | Used to find exact button labels, tab names, select options and drawer structure |
| App URL | `snow app` output, BUILD_PLAN.md or the user | The SPCS `*.snowflakecomputing.app` URL |
| UI manifest | `<app>/demo_scripts/VERIFIED_UI_MANIFEST.md` | Exact labels, if present |

## Workflow

### Step 1: Ask the run options (one `ask_user_question` call)

- **Script(s) to record**: list the `demo_script_*.html` files found.
- **Voice** (always ask, never pick one silently; skip only if the user already named it in this conversation): default `en-US-AndrewMultilingualNeural` (US male, highest quality). Offer: `en-US-AvaMultilingualNeural` (US female), `en-GB-RyanNeural` / `en-GB-SoniaNeural` (UK), `en-IE-ConnorNeural` / `en-IE-EmilyNeural` (Irish). The Irish and UK voices are older and less natural; offer a 20-second sample before a full run. The user can type any other edge-tts voice name.
- **Speed** (always confirm it in the same question): default `+10%` faster (natural for demo narration); offer `+0%` (normal) and `+5%`, or any other speed the user types (e.g. `+15%`, `-5%`). Write it to `"rate"` in recording.config.json.
  **Match the voice to the script's language** (the demo language from pitchlab-builder; check `<html lang>` in the script). For a non-English script, default to that language's voice and offer the alternative: French `fr-FR-VivienneMultilingualNeural` / `fr-FR-DeniseNeural`, German `de-DE-KatjaNeural` / `de-DE-ConradNeural`, Spanish `es-ES-ElviraNeural` / `es-ES-AlvaroNeural`, Italian `it-IT-ElsaNeural` / `it-IT-GiuseppeMultilingualNeural`, Portuguese `pt-PT-RaquelNeural` / `pt-BR-FranciscaNeural`, Dutch `nl-NL-FennaNeural` / `nl-NL-MaartenNeural`, Polish `pl-PL-ZofiaNeural` / `pl-PL-MarekNeural`, Swedish `sv-SE-SofieNeural` / `sv-SE-MattiasNeural`, Danish `da-DK-ChristelNeural` / `da-DK-JeppeNeural`, Norwegian `nb-NO-PernilleNeural` / `nb-NO-FinnNeural`, Finnish `fi-FI-NooraNeural` / `fi-FI-HarriNeural`, Turkish `tr-TR-EmelNeural` / `tr-TR-AhmetNeural`, Hebrew `he-IL-HilaNeural` (female) / `he-IL-AvriNeural` (male), Arabic `ar-SA-ZariyahNeural` / `ar-SA-HamedNeural` (Saudi), `ar-AE-FatimaNeural` / `ar-AE-HamdanNeural` (UAE), `ar-EG-SalmaNeural` / `ar-EG-ShakirNeural` (Egypt). The narration language follows the voice (`he-IL-...` is Hebrew, `nb-NO-...` is Norwegian), so the number rewrites follow too. Every language in PitchLab's list has a voice and number rules. Never narrate a non-English script with an English voice.
- **Version name**: e.g. `business` or `business_v2`. Never overwrite an earlier MP4 the user has seen; use a new variant name.

**Stop**: wait for the answers.

**Structure check (business and expert scripts; executive framing).** These must open with a company overview and introduce each use case before its section (pitchlab-builder 3.2.1); without them a viewer with no context cannot follow the video. From the app folder run `python3 $SKILL_DIR/../pitchlab-builder/scripts/check_scripts.py --structure-only < /dev/null`. If the chosen script FAILS (scripts built before the gate existed often do), tell the user what is missing and offer, via `ask_user_question`, to add the intros in the click map before recording: a new variant (e.g. `business_v2`) whose generator copies the proven steps, prepends 3-5 overview beats on the landing page and inserts one intro beat per use case carrying that use case's navigation click, every fact taken from the PRD Company Overview and UC sections (write them in the step generator, one intro beat per use case). Record as-is only if the user says so, and say in the final report that the intros are missing.

### Step 2: Set up the recording folder (once per app)

First check and install the tools (quick when present; `timeout_ms: 1800000` the first time):

```bash
python3 $SKILL_DIR/../pitchlab-shared/setup_check.py demo < /dev/null
```

It installs what is missing: Homebrew `ffmpeg`/`ffprobe` and Node.js, the shared venv with `edge-tts`
(`build_audio.py` finds it there if `edge-tts` is not on PATH), and the Snowflake CLI for the verified reset
(in its own venv if `snow` is absent; set `snow_bin` in the config to the path it prints). If it ends with
`Still needed` (for example no Homebrew, or no Snowflake CLI connection), show the user those lines: Homebrew
needs their password, and `snow connection add` is interactive (suggest `! <command>`). Then:

```bash
mkdir -p <app>/recording && cd <app>/recording
cp $SKILL_DIR/scripts/{record.mjs,build_audio.py,mux.py,title_card.mjs,extract_script.py,pronunciation_audit.py,revoice.py,fit_to_slots.py,reset.py} .
echo "$(cd "$SKILL_DIR/.." && pwd)" > .pitchlab_skills   # lets the copied scripts find pitchlab-shared
CI=1 npm install --no-audit --no-fund -D playwright < /dev/null   # timeout_ms 900000
npx playwright install chromium < /dev/null
```

Then write `recording.config.json`:

```json
{
  "app_url": "https://<prefix>-<account>.snowflakecomputing.app",
  "ready_text": "<text always visible on the landing page once loaded, e.g. a card title>",
  "title": "<Company> Operational Intelligence",
  "accent": "#8fb4ff",
  "output_prefix": "<company>_demo",
  "voice": "en-US-AndrewMultilingualNeural",
  "voices": {"business_v3": "en-IE-ConnorNeural"},
  "pronounce": [["\\bare read\\b", "are red"], ["\\bAcme\\b", "Ack-mee"]],
  "pronounce_ok": ["CAPA", "Riverside", "records@s04_b02"],
  "reset_sql": "CALL <DB>.APP.RESET_ALL_DEMO()",
  "reset_expect": "All demo scenarios reset",
  "snow_connection": "<connection name>"
}
```

`reset_sql` turns on the verified reset: `record.mjs` runs `reset.py` before every take (up to 4 attempts, the output must contain `reset_expect`) and refuses to record if it fails (exit code 5, `RESET_FAILED`), then resets again after the take. For a partial test take of later steps that needs the data an earlier take created (e.g. testing steps 21-28 of a long run without re-running steps 1-20), add `--no-reset`; never use it for a take you will mux. Optional `snow_bin` sets the snow CLI path. `language` (e.g. `"fr"`) overrides the narration language, which otherwise comes from the voice (`fr-FR-...` is French).

Add `recording/auth.json` to `.gitignore`. It holds a live session. **Add `recording` to the `ignore:` list in the app's `app.yml`**: otherwise `snow app deploy` uploads every video and clip into the app bundle.

Narration speed is `"rate"` in the config (default `+10%`, which sounds natural for demo narration; per-video override with `"rates": {"<variant>": "+0%"}`). The rate is part of the clip cache key.

### Step 3: Sign in once

Run `node record.mjs --login < /dev/null` with `run_in_background: true`. A Chromium window opens on the Snowflake login. It is a separate app and often opens **behind** other windows. Only after launching it, ask the user (via `ask_user_question`) to find **Chromium** in the Dock or with Cmd+Tab, sign in until the app's landing page appears, then confirm. If they missed it, the process waits 10 minutes: check `bash_output` (still running means the window is still open) before relaunching. Check the background output for `Saved session`.

**The session expires after a few hours.** Symptoms: exit code 3 (`SESSION_EXPIRED`), or, mid-take, a cascade of timeouts and exit code 4 (`ABORT`). Fix by re-running `--login` and re-taking. Never mux a take that aborted.

### Step 4: Author the click map `steps.<variant>.json`

1. Run `python3 extract_script.py ../demo_scripts/demo_script_<variant>.html draft.<variant>.json < /dev/null`. This produces one step per script step, SAY split into beats, with `screen` and `cues` hints. Scripts in any demo language parse, right-to-left included: localized labels (`À L'ÉCRAN :`, `À DIRE :`, `על המסך:`, `לומר:`) are stripped and localized cues (`[CLIC : …]`, `[ONGLET : …]`, `[לחיצה: …]`, `[انقر: …]`) are listed. In right-to-left apps the layout is mirrored, but clicks target labels, not positions, so the click map is authored the same way. `cues` is a hint only: an empty list does not mean the step has no clicks, so always read `screen`.
2. For every `[CLICK]` / `[SELECT]` cue, **grep the app source** for the exact label and the element type: button, tab, link, combobox, row, card, or a nested `span[role=button]`. Read the surrounding JSX. You need to know what must be visible first (expanded rows, opened drawers, search results) and what text appears only after the result loads.
3. Write `steps.<variant>.json` (format below). Pair each click with the sentence that names it, and put the click first in that beat. See `references/example_steps.json` for a complete 16-step example.

**Step format:**
```json
[{ "step": 1, "title": "...", "beats": [
   { "say": "One or two sentences of the script's SAY text.",
     "actions": [ { "do": "click", "role": "button", "text": "Run AI Quote Analysis" },
                  { "do": "waitText", "text": "Analysis completed", "timeout": 90000 } ],
     "gap": 0.9 } ] }]
```

A beat's clip starts when its first action starts. The beat ends at max(actions done, clip length) + `gap`. The default gap is 0.35 s, or 0.9 s on a step's last beat; use 0.9/1.8 for an unhurried feel.

**Actions:**

| `do` | Fields | Use |
|---|---|---|
| `navigate` | `path` | First step only (goto URL + path) |
| `clickLink` | `text` | Side-nav / page links (role link, exact) |
| `tab` | `text` | Tabs (role tab) |
| `click` / `hover` | `text` + one of: `role` (`exact`, `last`), `css` (`first`), or neither (getByText, `exact`) | Buttons, rows, cards, KPI labels to point at |
| `select` | `current`, `option` | Radix/shadcn select: combobox whose visible text contains `current`, then the option |
| `waitText` | `text` or `any` (list), `timeout` | Wait for a result to be visible (hidden copies, e.g. in a closed dialog, are ignored). `any` waits for whichever text appears first: use it when a progress dialog may close on its own, listing the dialog's done title and something that only exists once the result is there |
| `expect` | `text`, `timeout` (default 8000) | Assert a figure the beat speaks is on screen; a miss is a failed action ("narration says X but it is not on screen") |
| `scrollTo` / `scrollTop` / `scrollBy` | `text` / - / `y` | Smooth scrolling |
| `pause` | `ms` | Dwell |
| `key` | `key` | e.g. `Escape` to close dialogs |
| `type` | `value` + one of `placeholder` (substring), `label`, or the `click` fields; optional `paste`, `delay` | Fill a text field: clicks it, clears it, then types `value` visibly (35 ms a key) or, with `"paste": true`, all at once (long notes or transcripts). Prefer `placeholder`: many forms do not link their labels to inputs |

Any action can take `"optional": true` for a target that only sometimes appears (e.g. a warning dialog such as "Generate anyway"): if it is not visible within 4 s (or `timeout`), it is skipped and not counted as a failure.

**Authoring rules (each one came from a failed take):**
- **Spoken figures are checked on screen:** in every beat whose SAY quotes an on-screen result value (a KPI, a before/after, a counter), add `{"do": "expect", "text": "<the figure exactly as displayed>"}` after the actions that produce it. Values that move with refreshes or time can differ per take (a revenue-per-visitor KPI read 18,09 € in one take and 18,20 € in another); the check turns that into a failed action you fix before muxing, not a wrong number in the video. Quote the final, settled value (VERIFIED_FACTS.md lists values by state) and `waitText` for the text that only appears once it has settled.
- **AI and procedure results:** put the trigger click and its `waitText` in the beat that says "Watch..." or "Here:". Narration about the result goes in the next beat, so it only starts once the result is on screen.
- **Unique wait text:** `waitText` must be text that appears *only after* the result. Static KPI labels such as "completeness warnings" give a false pass.
- **Close drawers and overlays explicitly:** use a selector scoped to the drawer header, e.g. `{"css": "div.fixed.right-0 div.sticky button", "text": "", "first": true}`. The side-nav is also `position: fixed`, and an empty-text css match with `.last()` hits the wrong button. One stuck overlay breaks every later step. When a drawer has an overlay, click the next tab twice (the first click dismisses the overlay).
- **Clickable buttons nested inside clickable rows:** target the inner `span[role=button]`. `getByRole('button', {name})` matches the outer row.
- **Ambiguous text:** text such as a site name may exist in a filter chip *and* a card. Target the card by `css: "button"` plus a unique sub-text (e.g. its system label).
- **Role or filter switches reset page state.** Re-enter inputs (e.g. click "Use example" again) and add a pause of about 3 s after the switch.
- **State is not kept across navigation.** A result tab you leave is empty when you come back, so end on a page that loads with content (e.g. a dashboard tab).
- **Selects:** use `current` text that is unique among the visible comboboxes. When several show "All", select them in order, because each one changes after selection.

### Step 5: Pronunciation pass (MANDATORY, before any audio)

The rewrite rules, heteronym and acronym lists and the audit live in `$SKILL_DIR/../pitchlab-shared/pronunciation.py`, shared with pitchlab-slides-recorder; `build_audio.py` and `pronunciation_audit.py` import it. Extend the lists there, not in a copied script. Words written by your own `pronounce` replacements (e.g. "Skeevoh") are not re-flagged.

The voice cannot tell "read" (reed) from "read" (red), or "live production" (lyve) from "lives in" (liv). It also reads IDs, acronyms and symbols badly. Do a full pass of every sentence:

1. `python3 pronunciation_audit.py <variant> < /dev/null`. This applies the same rewrite as build_audio, then writes `out/<variant>/pronunciation_audit.md` listing, with spoken context:
   - **HETERONYM**: every occurrence of about 70 common heteronyms (read, live/lives, lead, close, record, present, project, estimate, minute, use, route, contract, insert, resume...).
   - **ACRONYM**: ALL-CAPS tokens not in the known list. Decide whether each is spelled out (N-C-R) or said as a word (CAPA).
   - **CODE**: alphanumeric IDs left after rewriting.
   - **SYMBOL**: units and symbols the voice may skip (/, ⌀, µm, mm, 3x, e.g., vs).
   - **NAME**: each distinct proper noun once (people, places, brands, e.g. the customer's company, product and site names).
2. **Resolve every row by reading its context**, as a careful human narrator would:
   - wrong or ambiguous: add a context-specific rule to `pronounce` in recording.config.json (e.g. `["\\bare read\\b", "are red"]`, `["\\bSOPs\\b", "S-O-Ps"]`, `["\\bAcmera\\b", "Ack-MAIR-uh"]`);
   - already right: add it to `pronounce_ok`. **Heteronyms must be approved per sentence** as `word@sNN_bNN` (e.g. `estimate@s02_b01`), never as a bare word: "read" may be right in one sentence and wrong in the next. Bare tokens are allowed for acronyms and names only.
   Never use blanket word replacements; fix the phrase.
   - Config rules run on the **raw** text, before the built-in ID and range rewrites, so match IDs with their hyphens (e.g. `\\bJOB(?=[- ]\\d)`). Check a rule by printing `speakable()` on the sentence.
   - Ask the user once for any company or person name you can't confirm (a name spelt one way can be said quite another).
3. Re-run until it prints `Unresolved: 0`.
4. **Listen check:** generate audio (Step 6), then play the clips of every beat that had a NAME or ACRONYM row (`afplay out/<variant>/sNN_bNN.mp3`), or ask the user to listen to those beats. Fix and regenerate any that are wrong.
5. Ask the user (once) how the company and people names are pronounced if there is any doubt.

Built-in rewrites (no action needed). They follow the narration language (the voice's, or `language` in the config):
- **English:** `£4.8M` becomes "4.8 million pounds" (also €/$, K and B); ranges such as `200–300` become "200 to 300"; `±` becomes "plus or minus".
- **French:** `1 234 800` is read as one number; `8,4 M€` becomes "8 virgule 4 millions d'euros" (`94,0 M€`: "94 millions d'euros"; also `Md€`, `k€`); `−28 %` becomes "moins 28 %"; `70-80 %` becomes "70 à 80 %"; `±` becomes "plus ou moins".
- **German, Spanish, Italian, Portuguese, Dutch, Polish, Swedish, Danish, Norwegian, Finnish, Turkish, Hebrew, Arabic** (`LANG_PACKS` in the shared module, so every PitchLab language is covered): amounts with a currency symbol before or after the number and a scale (K/M/B and local forms such as `Mio.`, `Mrd.`, `mln`, `Mln`) are read in that language (`4,8 Mio. €` "4 Komma 8 Millionen Euro", `4,8 M€` "4 coma 8 millones de euros", `4,8 mln zł` "4 przecinek 8 milionów złotych", `4,8 mio. kr.` "4 komma 8 millioner kroner", `₺4,8M` "4 virgül 8 milyon lira", `₪4.8M` "4.8 מיליון שקלים", `4.8M $` "4.8 مليون دولار"); `1.234.800` is read as one number in the decimal-comma languages; ranges use the local word (bis, a, tot, do, till, til, ile, עד, إلى; Finnish ranges are left to the voice, which picks the case); the Unicode minus, `±`, `&` and `R²` are spoken in the language.
- **Any other language** gets the language-neutral rewrites only (IDs, direction marks), never English words, so do a manual listen of every number. To add a language, add an entry to `LANG_PACKS` and a case to `test_pronunciation.py`.
- Heteronym checks are English-only; acronyms and names are still flagged in every language. In **Hebrew and Arabic** narration every Latin-script word (Snowflake, Dynamic Tables) is flagged as a NAME: listen to how the voice says it, approve it in `pronounce_ok`, or respell it in Hebrew or Arabic letters with a `pronounce` rule.
- All languages:
  - IDs such as `JOB-2026-0334` are read as "JOB 2026 0334", not "2026 to 0334";
  - `AI_COMPLETE` becomes "A.I. complete", and UPPER_SNAKE names are read as words;
  - `GD&T`, `PoV`, `§` and `R²` are expanded;
  - adjective "live" becomes "lyve" after a/the/is/go/run and before production/data/demo.
  - invisible direction marks (LRM, RLM, isolates) copied from right-to-left text are removed before voicing.
- Self-test after changing the shared module: `python3 $SKILL_DIR/../pitchlab-shared/test_pronunciation.py`, then (maintainers only) `~/.snowflake/cortex/pitchlab-dev/run_all_checks.py` to prove no existing script's spoken text changed.

### Step 6: Narration

`python3 build_audio.py <variant> < /dev/null` (timeout 1800000). It makes one MP3 per beat, retries edge-tts up to 8 times with backoff (the service intermittently returns NoAudioReceived), rejects truncated clips (under 0.25 s per word), and caches by voice and text. Re-running regenerates only changed clips.

If a pronunciation is fixed after recording, only that clip is regenerated. Re-mux without re-recording if the new clip is no longer than its beat (check `end - start` in timeline.json).

Report the total narration length.

### Step 7: Record

1. Reset demo state: with `reset_sql` in the config this is automatic and verified (`[reset before] RESET OK`); without it, run the reset SQL yourself and check it succeeded, because a reset that fails with "Connection is closed" leaves the previous take's changes in place.
2. Tell the user the expected time (about narration total + 15%), then run `node record.mjs <variant> < /dev/null`. Exit code 5 (`RESET_FAILED`) means nothing was recorded: fix the connection and re-run.
3. Read the output. Any `! <action> failed` line means fix the click map (Step 4 rules) and re-take after a reset. Find the cause by extracting a frame at the failing beat (`ffmpeg -ss <t> -i out/<variant>/*.webm -frames:v 1 dbg.jpg`, with t from timeline.json) and looking at it.
4. Repeat until `failed actions: 0`.

### Step 8: Mux and verify

1. Run `python3 mux.py <variant> "<subtitle>" < /dev/null`. This produces `<output_prefix>_<variant>.mp4` with a 3 s title card.
2. Run `ffprobe` and check that the video and audio durations match within about 3 s.
3. **Sync check:** for 3-5 click beats, compute `start - trim + 3` (trim = first beat start - 0.5) and extract a frame 1-2 s later. Confirm the cursor is on the element the sentence names, and that results are visible when they are described.
4. Reset demo state, `open` the MP4, and report: path, length, failed actions (0), the frames checked, pronunciation fixes made, any clips sped up to fit (count and maximum %), anything deliberately left out, and that `auth.json` should be deleted when finished.

## How audio-to-click sync works (do not simplify this away)

**Always author beats.** The recorder still accepts the legacy one-block-per-step format, but a take recorded that way only logs step starts, not click times. Its narration drifts, and it **cannot be re-synced or re-voiced later without a re-record** (one early executive video had to be re-taken). Never use it.

The user's hard requirement is that the voice describes what the cursor is doing *as it happens*. One clip per step drifts within seconds, so the design is:

1. **One clip per beat.** A beat is one or two sentences plus the actions they describe. build_audio writes `durations.json` with each clip's exact length.
2. **The clip is anchored to the beat's first action.** The recorder notes the time the beat starts (the moment the cursor begins gliding to the first target), runs the actions, then holds until `start + clip length + gap`. The beat ends at max(actions done, clip length) + gap, so the next sentence can never start before the screen has caught up.
3. **Results are narrated after they appear.** A trigger click and its `waitText` live in the beat that says "Watch...". The sentence describing the result is the next beat, so a slow AI call stretches the silence instead of the voice running ahead.
4. **The mux places each clip at its recorded start.** mux.py uses ffmpeg `adelay` per clip at `beat start - warm-up trim + 3 s title card`, then `amix`. Audio is never stretched or concatenated.
5. **Pacing comes from `gap`, not from pauses in actions.** A pause inside actions only adds silence when the actions outlast the clip.
6. **Verify with frames, not by assuming.** Extract frames at several click beats (Step 8) and confirm the cursor is on the element as the sentence names it.

## Stopping Points

- After Step 1 (options).
- At Step 3 (user sign-in, and again whenever the session expires).
- Step 5, only if name pronunciations are uncertain (ask once).
- After Step 8 (user reviews the video; offer tweaks such as pacing, pronunciation, wording or voice).

## Output

- `<app>/recording/<output_prefix>_<variant>.mp4`
- `<app>/recording/steps.<variant>.json` (reusable click map) and `out/<variant>/` (clips, timeline, raw webm)

## Variants and edits

- **Longer or slower version:** copy the steps file to a new variant. Add beats (company overview, intro per use case, glossary or "what we're looking at" lines, all grounded in the PRD or on-screen values) and set `gap` 0.9 / 1.8. A small Python generator that derives v2 from v1 keeps v1 untouched.
- **Changing the voice of an already-recorded video (no re-record):** set `"voices": {"<new_variant>": "<voice>"}` in the config, then run `python3 fit_to_slots.py <recorded_variant> <new_variant>` (re-run it after a TTS outage; it resumes). It reuses the recorded video and beat starts, trims each clip's lead/trail silence, speeds up any clip still too long (at most 10%), and writes `out/<new>/timeline.json`. Then run `mux.py <new>`. Re-record only if it reports `cannot fit` (or shorten those sentences). Re-voicing a business video with a voice about 4% slower than the original needed at most a 5.5% speed-up.
- **Changing the voice before recording:** change `voice` in the config, re-run build_audio (all clips regenerate), then record.
- **Wording changes the user asks for:** edit `say`, re-run build_audio, then re-record. A shorter clip in the same slot only needs a re-mux.
- **Pronunciation fixes to an already-recorded video:** update the config rules, run `python3 revoice.py <variant>` (re-run it if the TTS service drops out; it remembers which beats changed), check it reports `overflows: none`, then keep the old MP4 as `.prev.mp4` and re-mux. Only re-record if a clip overflows its slot by more than about 0.3 s.
- **edge-tts outages:** NoAudioReceived can persist for minutes, and is not caused by the text (the same sentence fails, then passes). Retry the whole command after 30 s; cached clips are kept.
