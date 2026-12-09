"""Narrate a PPTX from its speaker notes with edge-tts and render a 1080p MP4.

Each slide's notes get a voice matching their language (detected per slide).
Audio and video are built as two continuous streams with identical per-slide
durations and muxed in one pass, then checked for duration match and gaps.
Do NOT switch to per-slide MP4 clips + concat: looped stills overrun and the
narration drifts away from the slides.

Usage:
  make_video.py --pptx deck.pptx --png-dir slides --out deck.mp4
      [--inspect] [--audit] [--skip-audit] [--adopt-cache] [--voice es-ES-ElviraNeural]
      [--voice-map en=fr-FR-DeniseNeural] [--rate +10%] [--lead 0.6] [--pause 1.0] [--silent 3] [--stop-at TEXT]

--inspect prints each slide's detected language and chosen voice, then exits.
--audit writes <deck>.pronunciation_audit.md next to the deck and exits (code 2 if anything is unresolved).
Pronunciation rules live next to the deck in <deck>.pronounce.json: {"pronounce": [[regex, replacement]],
"pronounce_ok": [tokens, "word@NN_sMM" for a heteronym in slide NN sentence MM]}. The rewrite and the audit are
shared with pitchlab-demo-recorder (../../pitchlab-shared/pronunciation.py). A build runs the audit first
and stops (code 2) unless it is clean; --skip-audit is for quick drafts only.
Audio is cached per slide with a sidecar holding voice, rate and the spoken text, so after a rule or notes change
only the slides whose spoken text changed are re-voiced. --adopt-cache marks MP3s made before sidecars existed as
matching their unrewritten notes, so a first re-pass on an older build only re-voices what the rules change.
PNGs must be named slide_01.png ... (as written by export_pngs.sh).
"""
import argparse
import asyncio
import collections
import json
import os
_SKILLS = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # folder holding the PitchLab skills
import re
import subprocess
import sys

import edge_tts
from pptx import Presentation

sys.path.insert(0, os.path.join(_SKILLS, "pitchlab-shared"))
import pronunciation  # noqa: E402

# Every status line carries a wall-clock time and is flushed at once, so a slow step is
# distinguishable from a stuck one.
import builtins as _b, time as _t
def print(*a, **k):
    k.setdefault('flush', True)
    _b.print(_t.strftime('[%H:%M:%S]'), *a, **k)


VOICES = {
    # Andrew Multilingual (US) is the house English voice: the most natural edge-tts voice, used by both recorders.
    'en': 'en-US-AndrewMultilingualNeural',
    'fr': 'fr-FR-DeniseNeural',
    'es': 'es-ES-ElviraNeural',
    'de': 'de-DE-KatjaNeural',
    'it': 'it-IT-ElsaNeural',
    'pt': 'pt-PT-RaquelNeural',
    'nl': 'nl-NL-FennaNeural',
    'pl': 'pl-PL-ZofiaNeural',
    'sv': 'sv-SE-SofieNeural',
    'da': 'da-DK-ChristelNeural',
    'no': 'nb-NO-PernilleNeural',
    'fi': 'fi-FI-NooraNeural',
    'tr': 'tr-TR-EmelNeural',
    'he': 'he-IL-HilaNeural',
    'ar': 'ar-SA-ZariyahNeural',
}

# Small stopword lists are enough to tell these languages apart on a paragraph.
STOPWORDS = {
    'en': 'the and of to is that for with this we our are you it on as be by from',
    'fr': 'le la les des et est une pour que nous vous dans sur avec du pas qui ce à au aux ces cette chaque leur leurs être sont mais ou',
    'es': 'el la los las y es una para que nosotros con por del en se su lo al',
    'de': 'der die das und ist ein eine für wir sie mit von den zu nicht auf dem im',
    'it': 'il la le e è un una per che noi con del della di non sono gli alla',
    'pt': 'o a os as e é um uma para que nós com do da em não são por ao',
    'nl': 'de het een en is van voor dat wij met op niet zijn in te ook om',
    'pl': 'i w na z że się do nie to jest od po jak dla oraz są przez które może',
    # Swedish, Danish and Norwegian share most common words (på, vi, kan, den, og), so each lists only words that
    # tell it apart from the other two.
    'sv': 'och att är som för inte till ett också eller från mycket hur',
    'da': 'af hvad nogle mig dig efter nu meget bliver sådan være',
    'no': 'av hva noen meg deg etter nå mye blir slik ikkje',
    'fi': 'ja on että ei se mitä kuin myös tai ovat olla tämä joka sekä kanssa voi',
    'tr': 've bir bu için ile da de çok daha olarak gibi ama en ne olan kadar',
}


# Hebrew and Arabic are told apart by their alphabet; stopwords only separate the Latin-script languages.
SCRIPTS = {'he': re.compile(r'[\u0590-\u05ff\ufb1d-\ufb4f]'), 'ar': re.compile(r'[\u0600-\u06ff\u0750-\u077f\ufb50-\ufdff\ufe70-\ufeff]')}


def detect_language(text):
    letters = sum(c.isalpha() for c in text) or 1
    for lang, script in SCRIPTS.items():
        # a third of the letters: the notes are in that language even with English product names mixed in
        if len(script.findall(text)) >= max(3, letters / 3):
            return lang
    words = re.findall(r"[^\W\d_]+(?:'[^\W\d_]+)?", text.lower())
    scores = {lang: sum(w in set(sw.split()) for w in words) for lang, sw in STOPWORDS.items()}
    ranked = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)
    (lang, best), (_, second) = ranked[0], ranked[1]
    # Short notes give little evidence (one shared word like "de" can tip it), so require a
    # few hits and a clear lead; otherwise the slide follows the deck's main language.
    return lang if best >= 3 and best >= 2 * second else None


def run(cmd):
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def dur(path, stream=None):
    cmd = ['ffprobe', '-v', 'error']
    if stream:
        cmd += ['-select_streams', stream, '-show_entries', 'stream=duration']
    else:
        cmd += ['-show_entries', 'format=duration']
    out = subprocess.check_output(cmd + ['-of', 'csv=p=0', path])
    return float(out.decode().strip())


async def tts(text, path, voice, rate):
    # The service intermittently returns no audio or a truncated clip, so retry with backoff and
    # reject clips shorter than ~0.2 s per word (a size check alone misses truncation; 0.25 rejected
    # complete short clips at +10%).
    for attempt in range(8):
        try:
            await edge_tts.Communicate(text, voice, rate=rate).save(path)
            if os.path.getsize(path) > 1000 and dur(path) >= 0.2 * len(text.split()):
                return
            print('  retry', attempt, 'clip too short', flush=True)
        except Exception as e:
            print('  retry', attempt, e, flush=True)
        await asyncio.sleep(5 + attempt * 5)
    if os.path.exists(path):
        os.remove(path)  # never leave a broken clip in the cache
    raise RuntimeError('TTS failed for ' + path)


def sentences(text):
    return [p for p in re.split(r'(?<=[.!?؟۔])\s+', text) if p.strip()]  # also Arabic ? and full stop


def rules_path(pptx):
    return os.path.splitext(os.path.abspath(pptx))[0] + '.pronounce.json'


def load_rules(pptx):
    path = rules_path(pptx)
    if not os.path.exists(path):
        json.dump({'pronounce': [], 'pronounce_ok': []}, open(path, 'w'), indent=1)
    cfg = json.load(open(path))
    return [(p, r) for p, r in cfg.get('pronounce', [])], cfg.get('pronounce_ok', [])


def run_audit(pptx, notes, langs, main_lang, rules, ok):
    """One unit per sentence (ref NN_sMM). Each slide is audited in its own notes language."""
    units = [(f'{i:02d}_s{j:02d}', s, True, lang or main_lang)
             for i, (text, lang) in enumerate(zip(notes, langs), 1) for j, s in enumerate(sentences(text), 1)]
    rows = pronunciation.audit(units, rules, ok)
    report = os.path.splitext(os.path.abspath(pptx))[0] + '.pronunciation_audit.md'
    total = pronunciation.write_report(
        rows, report, os.path.basename(pptx),
        f'Resolve each row in `{os.path.basename(rules_path(pptx))}` next to the deck: add a context-specific '
        'respelling to `pronounce`, or add the token to `pronounce_ok` if the voice already says it right '
        '(heteronyms per sentence as `word@NN_sMM`, using the Ref column).')
    print(pronunciation.summary(rows))
    print('report:', report)
    return total


def plan(slides, voice_override, voice_map, stop_at=None):
    notes = []
    for s in slides:
        text = s.notes_slide.notes_text_frame.text.strip() if s.has_notes_slide else ''
        if stop_at:
            # Drop presenter-only material (e.g. a "LIKELY QUESTIONS" section) from the first matching line on.
            lines = text.splitlines()
            cut = next((i for i, l in enumerate(lines) if l.strip().lower() == stop_at.strip().lower()), None)
            if cut is not None:
                text = '\n'.join(lines[:cut]).strip()
        notes.append(re.sub(r'\s+', ' ', text))
    langs = [detect_language(n) if n else None for n in notes]
    counts = collections.Counter(l for l in langs if l)
    main = counts.most_common(1)[0][0] if counts else 'en'
    voices = []
    for lang in langs:
        lang = lang or main
        voices.append(voice_override or voice_map.get(lang) or VOICES.get(lang, VOICES['en']))
    return notes, langs, main, voices


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--pptx', required=True)
    ap.add_argument('--png-dir')
    ap.add_argument('--out')
    ap.add_argument('--work', help='cache dir (default: <out dir>/_work)')
    ap.add_argument('--inspect', action='store_true')
    ap.add_argument('--voice', help='force one voice for every slide')
    ap.add_argument('--voice-map', action='append', default=[], help='lang=Voice, repeatable')
    # +10% sounds natural for narration (same default as pitchlab-demo-recorder); --rate +0% for normal speed.
    ap.add_argument('--rate', default='+10%')
    ap.add_argument('--lead', type=float, default=0.6, help='silence before each narration')
    ap.add_argument('--pause', type=float, default=1.0, help='silence after each narration')
    ap.add_argument('--silent', type=float, default=3.0, help='seconds for slides with no notes')
    ap.add_argument('--stop-at', help='stop reading each slide\'s notes at the first line equal to this text (case-insensitive), e.g. "LIKELY QUESTIONS"')
    ap.add_argument('--audit', action='store_true', help='run the pronunciation audit only')
    ap.add_argument('--skip-audit', action='store_true', help='build even if the audit has unresolved rows (drafts only)')
    ap.add_argument('--adopt-cache', action='store_true', help='treat MP3s without a sidecar as voicing their unrewritten notes')
    a = ap.parse_args()

    slides = list(Presentation(a.pptx).slides)
    voice_map = dict(item.split('=', 1) for item in a.voice_map)
    notes, langs, main_lang, voices = plan(slides, a.voice, voice_map, a.stop_at)
    rules, ok = load_rules(a.pptx)

    print(f'main language: {main_lang}')
    for i, (n, lang, v) in enumerate(zip(notes, langs, voices), 1):
        flag = '' if lang in (None, main_lang) else '  <-- differs from main language'
        print(f'slide {i:2d}: {len(n):5d} chars  lang={lang}  voice={v}{flag}')
    if a.inspect:
        return
    unresolved = run_audit(a.pptx, notes, langs, main_lang, rules, ok)
    if a.audit:
        sys.exit(2 if unresolved else 0)
    if unresolved and not a.skip_audit:
        print(f'PRONUNCIATION GATE: {unresolved} unresolved rows; resolve them (see report) or pass --skip-audit for a draft.')
        sys.exit(2)
    if not (a.png_dir and a.out):
        sys.exit('--png-dir and --out are required unless --inspect or --audit')

    # ffmpeg resolves concat-list entries relative to the list file, so use absolute paths.
    png_dir = os.path.abspath(a.png_dir)
    out = os.path.abspath(a.out)
    work = os.path.abspath(a.work) if a.work else os.path.join(os.path.dirname(out), '_work')
    os.makedirs(work, exist_ok=True)

    pngs = [f'{png_dir}/slide_{i:02d}.png' for i in range(1, len(slides) + 1)]
    missing = [i for i, p in enumerate(pngs, 1) if not os.path.exists(p)]
    if missing:
        sys.exit(f'Missing PNGs for slides {missing} in {png_dir}')

    vid, aud, total, revoiced = [], [], 0.0, []
    for i, (text, voice, lang) in enumerate(zip(notes, voices, langs), 1):
        wav = f'{work}/w{i:02d}.wav'
        if text:
            mp3 = f'{work}/a{i:02d}_{voice}.mp3'
            spoken = pronunciation.speakable(text, rules, lang or main_lang)  # rewrites follow the notes' language
            meta, key = mp3 + '.txt', f'{voice}|{a.rate}|{spoken}'
            if a.adopt_cache and os.path.exists(mp3) and not os.path.exists(meta):
                open(meta, 'w').write(f'{voice}|{a.rate}|{text}')  # older builds voiced the raw notes
            fresh = os.path.exists(mp3) and os.path.getsize(mp3) > 1000 and os.path.exists(meta) and open(meta).read() == key
            if not fresh:
                await tts(spoken, mp3, voice, a.rate)
                open(meta, 'w').write(key)
                revoiced.append(i)
            ms = int(a.lead * 1000)
            run(['ffmpeg', '-y', '-i', mp3, '-af', f'adelay={ms}|{ms},apad=pad_dur={a.pause}',
                 '-ar', '48000', '-ac', '2', wav])
        else:
            run(['ffmpeg', '-y', '-f', 'lavfi', '-t', str(a.silent), '-i', 'anullsrc=r=48000:cl=stereo', wav])
        d = dur(wav)
        total += d
        vid += [f"file '{pngs[i - 1]}'", f'duration {d:.3f}']
        aud.append(f"file '{wav}'")
        print(f'slide {i}/{len(slides)} voiced ({d:.1f}s)', flush=True)
    vid.append(f"file '{pngs[-1]}'")  # concat demuxer needs the last frame repeated
    open(f'{work}/vid.txt', 'w').write('\n'.join(vid) + '\n')
    open(f'{work}/aud.txt', 'w').write('\n'.join(aud) + '\n')

    run(['ffmpeg', '-y', '-f', 'concat', '-safe', '0', '-i', f'{work}/vid.txt',
         '-f', 'concat', '-safe', '0', '-i', f'{work}/aud.txt',
         '-vf', 'fps=5,scale=1920:1080,format=yuv420p', '-c:v', 'libx264', '-preset', 'veryfast',
         '-tune', 'stillimage', '-c:a', 'aac', '-b:a', '192k', '-t', f'{total:.3f}',
         '-movflags', '+faststart', out])

    v, au = dur(out, 'v:0'), dur(out, 'a:0')
    gaps = subprocess.run(['ffmpeg', '-i', out, '-af', 'silencedetect=n=-50dB:d=3', '-f', 'null', '-'],
                          capture_output=True, text=True).stderr.count('silence_start')
    print(f'SAVED {out}')
    print(f're-voiced {len(revoiced)} slides: {revoiced}')
    print(f'expected {total:.2f}s  video {v:.2f}s  audio {au:.2f}s  gaps>3s {gaps}')
    if abs(v - au) > 0.5 or abs(au - total) > 0.5:
        sys.exit('CHECK FAILED: audio/video duration mismatch')


if __name__ == '__main__':
    asyncio.run(main())
