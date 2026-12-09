---
name: pitchlab-slides-recorder
description: "Turn your slides into a narrated MP4 video. Exports a PowerPoint deck's slides to PNG and render a narrated 1080p MP4 that reads the speaker notes aloud with edge-tts, choosing a voice per slide from the notes' language and verifying audio/video sync. Use when: the user wants a deck narrated, a read-aloud talk track video, slides exported to PNG, or a PPTX turned into an MP4. Triggers: pitchlab slides recorder, narrated-deck-video, narrate this deck, deck to MP4, slides to PNG, read-aloud talk track video, edge-tts presentation video, presentation video with voiceover."
---

# Narrated Deck Video

> **Paths:** `$SKILL_DIR` below is the base directory shown when this skill loads ("Base directory for this skill: ..."). The shared helpers are in `$SKILL_DIR/../pitchlab-shared/`. This works whether the skill is installed on its own, from the catalog or inside the pitchlab plugin.

Turns a PPTX into slide PNGs and an MP4 where each slide is shown while its
speaker notes are read aloud. macOS. Slides are rendered with PowerPoint when installed, otherwise
LibreOffice (headless), otherwise from a PDF the user exports.

## Inputs

- **Required:** path to the `.pptx`.
- **Optional:** output folder (default `~/Downloads/<deck-stem>_video/`), a voice
  override, speech rate (default `+10%`), and how to handle slides whose notes are in a
  different language from the rest of the deck.

## Prerequisites (Step 0: check and install, every run)

Run this first; it is quick when everything is present:

```bash
python3 $SKILL_DIR/../pitchlab-shared/setup_check.py slides < /dev/null
```

It checks and installs what is missing: Homebrew `ffmpeg`/`ffprobe`, and the shared venv
`~/.snowflake/cortex/venvs/narrated-deck` with `edge-tts`, `python-pptx` and `pymupdf`. Use `timeout_ms: 1800000`
the first time. If it ends with `Still needed`, show the user those lines:
- **No Homebrew:** the user installs it (it needs their password), then rerun.
- **No PowerPoint:** offer, via `ask_user_question`, (a) install LibreOffice and render headless
  (`setup_check.py slides --with-libreoffice`, about 700 MB; fonts can differ slightly), or (b) the user exports
  the deck to PDF themselves (Keynote: File > Export To > PDF; Google Slides: File > Download > PDF) and gives you
  the path. Notes are still read from the `.pptx`, so keep both.
- Network access is needed (edge-tts is an online service).

Below, `PY` is that venv's `bin/python` and `SKILL` is this skill's directory.

## Workflow

### Step 1: Inspect notes and voices

```bash
$PY $SKILL/scripts/make_video.py --pptx "<deck.pptx>" --inspect
```

This prints each slide's note length, detected language and chosen voice, and
marks slides that differ from the main language. Default voices: en-US AndrewMultilingual
(the house English voice: do not pass a different English voice unless the user asks for one),
fr-FR Denise, es-ES Elvira, de-DE Katja, it-IT Elsa, pt-PT Raquel, nl-NL Fenna,
pl-PL Zofia, sv-SE Sofie, da-DK Christel, nb-NO Pernille, fi-FI Noora, tr-TR Emel,
he-IL Hila, ar-SA Zariyah: every language in PitchLab's list. Hebrew and Arabic notes are
recognised by their alphabet (English product names mixed in are fine); the others by
common words (Swedish, Danish and Norwegian by the words that differ between them; check
`--inspect` on short Nordic notes, which can fall back to the deck's main language).
For Gulf or Egyptian Arabic, or a male voice, use e.g. `--voice-map ar=ar-AE-HamdanNeural`
or `--voice-map he=he-IL-AvriNeural`.

If any slide is flagged, or a slide has no notes, tell the user. A flagged slide
is often a short boilerplate English slide in a foreign-language deck, and gets
a different narrator. Options: keep the matching voice (default), force the main
voice with `--voice-map en=<main voice>`, or translate those notes in the PPTX
first. Don't edit the deck without asking. Continue with the default if the user
has already said to just build it.

**Then ask which voice and speed to use (one `ask_user_question` call), every run, before any audio.** Never pick a
voice silently. Put the deck's main language in the question and pre-select the default:
- **Voice**: default `en-US-AndrewMultilingualNeural` for English (US male, the most natural voice). Offer
  `en-US-AvaMultilingualNeural` (US female), `en-GB-RyanNeural` / `en-GB-SoniaNeural` (UK; older and less natural,
  offer a 20-second sample first). For a non-English deck, offer that language's default from the list above and
  its alternative (see pitchlab-demo-recorder Step 1 for the full list per language). The user can type any other
  edge-tts voice name.
- **Speed** (always confirm it in the same question): default `+10%` faster (natural for narration); offer `+0%` (normal) and `+5%`, or any other speed the user types (e.g. `+15%`, `-5%`).
Pass the answers as `--voice-map <lang>=<voice>` (or `--voice <voice>` for one voice on every slide) and `--rate`.
Skip the question only if the user already named the voice and speed in this conversation.

### Step 2: Pronunciation pass (MANDATORY, before any audio)

This uses the same mechanism as pitchlab-demo-recorder Step 5. The rewrite rules and the audit live in one shared
module, `$SKILL_DIR/../pitchlab-shared/pronunciation.py`, so a fix to the lists or the built-in rewrites
reaches both skills.

1. Run the audit (pass the same `--stop-at` you will build with, so it audits exactly what is read):
   `$PY $SKILL/scripts/make_video.py --pptx "<deck.pptx>" --audit [--stop-at "LIKELY QUESTIONS"]`
   It writes `<deck>.pronunciation_audit.md` next to the deck, and creates `<deck>.pronounce.json` if it is
   missing. Rows are HETERONYM, ACRONYM, CODE, SYMBOL and NAME, each with its spoken context and a Ref of
   `NN_sMM` (slide NN, sentence MM).
2. Resolve every row in `<deck>.pronounce.json` (it travels with the deck):
   - wrong or ambiguous: add a context-specific rule to `pronounce`, as `[regex, replacement]`
     (e.g. `["\\bAcmera\\b", "Ack-MAIR-uh"]`). Never use a blanket word replacement; fix the phrase.
   - already right: add it to `pronounce_ok`. Approve heteronyms per sentence as `word@NN_sMM`, never as a bare
     word. Bare tokens are allowed for acronyms, codes and names only.
   - Words written by your own replacements (e.g. `Skeevoh`) are not re-flagged.
   - Rules run on the raw notes, before the built-in ID, money and range rewrites. Heteronym checks run on
     English slides only.
   - The built-in rewrites follow each slide's notes language: English (`£4.8M` "4.8 million pounds",
     `200–300` "200 to 300"), French (`1 234 800` as one number, `8,4 M€` "8 virgule 4 millions d'euros",
     `−28 %` "moins 28 %", `70-80 %` "70 à 80 %"), and every other PitchLab language: German, Spanish,
     Italian, Portuguese, Dutch, Polish, Swedish, Danish, Norwegian, Finnish, Turkish, Hebrew and Arabic (amounts, scales such as `Mio.`/`mln`, ranges, minus and ± in that language; see pitchlab-demo-recorder
     Step 5). Any other language gets only the language-neutral rewrites (never English words), so listen to
     every number. Invisible direction marks from right-to-left notes are removed before voicing.
   - Hebrew and Arabic slides: every Latin-script word (Snowflake, Cortex) is flagged as a NAME. Listen once,
     approve it, or respell it in the notes' script with a `pronounce` rule.
3. **Ask the user rather than guess.** Resolve what the sentence makes clear yourself (most heteronyms). Then use
   `ask_user_question` **once, in one batch**, for anything that needs a human: how a company or person name is
   said, and whether an acronym is spelled out (M-E-D-D-P-I-C-C) or said as a word. Write the answers into the
   rules file.
4. Re-run `--audit` until it prints `Unresolved: 0`.

**The build is gated.** Step 4 runs the audit first and stops with exit code 2 and the report path if anything
is unresolved. That is not a failure to report: go back to item 2 and ask the user as in item 3. Use
`--skip-audit` only when the user explicitly wants a quick draft, and say in the report that the pass was skipped.

### Step 3: Export PNGs

```bash
bash $SKILL/scripts/export_pngs.sh "<deck.pptx or user-exported deck.pdf>" "<out>/slides" "$PY"
```

This renders a PDF (PowerPoint through its sandbox folder; else LibreOffice headless; or the PDF you pass), then
rasterizes it to `slide_01.png ...` at 150 dpi (2000x1125). It prints which renderer it used. Exit code 3 means
no renderer: go back to Step 0's PowerPoint options. With LibreOffice, look at one slide for font or layout
differences and tell the user. Do **not** drive Keynote by script. Its export
hangs on PPTX imports with AppleEvent timeouts; if it is hung, run
`pkill -9 Keynote`.

Check that the printed page count matches the slide count, and open one content
slide PNG with the read tool to confirm it rendered. If PowerPoint shows a
dialog or times out, ask the user to dismiss it and then rerun.

### Step 4: Build the MP4

```bash
$PY $SKILL/scripts/make_video.py --pptx "<deck.pptx>" --png-dir "<out>/slides" \
  --out "<out>/<Deck>_Narrated.mp4" [--voice-map en=fr-FR-DeniseNeural] [--rate +10%] [--stop-at "LIKELY QUESTIONS"]
```

The script works as follows:

- It voices each slide (with retries), adds a 0.6 s lead-in and a 1 s tail, and
  gives slides with no notes 3 s of silence.
- It builds the video track (stills with per-slide durations) and the audio
  track as two continuous concat streams and muxes them once. This is what keeps
  the narration in sync. Never revert to building one MP4 per slide and joining
  them, because that causes drift.
- It caches MP3s in `<out>/_work`, each with a `.txt` sidecar of voice, rate and the exact spoken text. A rebuild
  re-voices only slides whose spoken text changed (a notes edit or a new pronunciation rule) and prints
  `re-voiced N slides: [...]`.
- Retries edge-tts 8 times with backoff and rejects truncated clips (under 0.25 s per word). A failed clip is
  deleted, so a rerun never trips over a broken cache file.

### Re-pass after a pronunciation fix

Edit `<deck>.pronounce.json`, re-run `--audit` to `Unresolved: 0`, then re-run Step 4 with the same options.
Only the affected slides are re-voiced, and slide timings follow the new audio, so nothing else needs redoing.
For a video built before sidecars existed, add `--adopt-cache` once: it marks the old MP3s as voicing their
unrewritten notes, so only slides the rules actually change are re-voiced.

Allow about 1 minute per slide (re-voiced slides only). Run it in the background with output to a log
(`> <out>/build.log 2>&1`). Every line is timestamped `[HH:MM:SS]`. In each progress update, give the current time
(`date +%H:%M:%S`) and the latest log line ("21:47 — slide 8/17 voiced; slide 7 needed 7 edge-tts retries"), so the
user can tell slow (edge-tts outages) from stuck. Never just say "still running".

### Step 5: Verify

The script prints the expected, video and audio durations and the count of
silent gaps over 3 s. It exits non-zero if the durations differ by more than
0.5 s. Success means:

- the video and audio durations match within 0.5 s;
- there are 0 gaps, apart from any slides with no notes, which are 3 s of
  intentional silence;
- one PNG was visually checked.

If a check fails, delete the affected cached MP3s and rerun Step 4. Don't report
the video as done.

## Stopping Points

- After Step 1: the voice and speed question (every run, unless the user already named both).
- After Step 1, if slides are flagged or have no notes: tell the user. Ask only
  if they haven't already said to build it.
- Step 2: one batched question for names and acronyms you can't resolve from context.
- If PowerPoint export fails twice: stop and report.

## Output

- `<out>/slides/slide_NN.png`
- `<out>/<Deck>_Narrated.mp4` (1080p H.264/AAC)
- A short report covering: path, duration, voice(s) used, flagged slides, pronunciation fixes made (and the
  slides re-voiced), and the check results. Say that the audio was not listened to.
