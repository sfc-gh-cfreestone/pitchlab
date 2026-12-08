"""Shared pronunciation rules and audit for the narration skills (pitchlab-demo-recorder, pitchlab-slides-recorder).

edge-tts ignores SSML phonemes, so pronunciation is fixed by rewriting the text before it is voiced:
  speakable(text, rules, lang)  -> the exact string the voice receives (project rules first, then the built-ins)
  audit(units, rules, ok, lang) -> rows of words the voice may get wrong, with spoken context
  write_report(...)             -> markdown report; returns the unresolved count
Project rules are [[regex, replacement], ...] ("pronounce"); approvals are exact tokens ("pronounce_ok").
Heteronyms are approved per sentence as "word@<ref>", never as a bare word.
Built-in rewrites are per language: English (default) and French. lang_of(voice) maps an edge-tts voice to its language.
"""
import re

# Phonetic respellings for words the voice gets wrong. Keep them context-specific,
# e.g. "live production" -> lyve but "lives in two heads" stays /liv/. Project-specific rules go in the config.
BUILTIN = [
    (r"\blive (production|in seconds|index|data|demo|view)\b", r"lyve \1"),
    (r"\b(a|an|the|is|are|was|were|go|goes|went|gone|going|now|stays?|run|runs) live\b", r"\1 lyve"),  # adjective/adverb
    (r"\bqueried live\b", "queried lyve"),
    (r"\bAI_([A-Z_]+)\b", lambda m: "A.I. " + m.group(1).replace("_", " ").lower()),  # AI_COMPLETE -> "A.I. complete"
    (r"\b([A-Z]+(?:_[A-Z]+)+)\b", lambda m: m.group(1).replace("_", " ").lower()),     # VECTOR_COSINE_SIMILARITY
    (r"\bGD&T\b", "G D and T"),
    (r"\bPoV\b", "P O V"),
    (r"\bNext\.js\b", "Next J S"),
    (r"§", "clause "),
]
CURRENCY = {"£": "pounds", "€": "euros", "$": "dollars"}

# French: thousands are grouped with (narrow) spaces, the decimal mark is a comma, the currency follows the
# number (8,4 M€), and ranges read "à". Run after the project rules, so a project can still override any of it.
FR_SCALE = {"Md€": "milliards d'euros", "M€": "millions d'euros", "k€": "mille euros"}


def lang_of(voice):
    """'fr-FR-VivienneMultilingualNeural' -> 'fr'. Unknown or empty -> 'en'."""
    m = re.match(r"([a-z]{2})-", voice or "")
    return m.group(1) if m else "en"


def _french(s):
    s = re.sub(r"(?<=\d)[ \u00a0\u202f](?=\d{3}(?!\d))", "", s)  # 1 234 800 -> 1234800 (repeat-safe: lookahead)
    s = re.sub(r"(?<=\d)[ \u00a0\u202f](?=\d{3}(?!\d))", "", s)
    for sym, words in FR_SCALE.items():
        s = re.sub(r"(\d+),0\s?" + re.escape(sym), rf"\1 {words}", s)             # 94,0 M€ -> 94 millions d'euros
        s = re.sub(r"(\d+),(\d+)\s?" + re.escape(sym), rf"\1 virgule \2 {words}", s)
        s = re.sub(r"(\d+)\s?" + re.escape(sym), rf"\1 {words}", s)
    s = re.sub(r"−(?=\d)", "moins ", s)                        # Unicode minus: −28 % -> moins 28 %
    s = re.sub(r"\b[A-Za-z][\w]*(?:-\w+)*-\d[\w-]*", lambda m: m.group(0).replace("-", " "), s)  # IDs
    s = re.sub(r"(\d)\s*[–-]\s*(\d)", r"\1 à \2", s)               # 70-80 % -> 70 à 80 %
    return s.replace("±", "plus ou moins ").replace("R²", "R deux").replace("&", "et")


def speakable(s, rules=(), lang="en"):
    """Apply project rules (on the raw text), then the built-in rewrites for the narration language."""
    for pat, rep in list(rules) + BUILTIN:
        s = re.sub(pat, rep, s)
    if (lang or "en") == "fr":
        return _french(s)
    for sym, word in CURRENCY.items():
        s = re.sub(re.escape(sym) + r"(\d+(?:\.\d+)?)M\b", rf"\1 million {word}", s)
        s = re.sub(re.escape(sym) + r"(\d+(?:\.\d+)?)K\b", rf"\1 thousand {word}", s)
        s = re.sub(re.escape(sym) + r"(\d+(?:\.\d+)?)B\b", rf"\1 billion {word}", s)
    # IDs such as JOB-2026-0334 or OEM-PRG-2026-114 are read as "JOB 2026 0334", never "2026 to 0334"
    s = re.sub(r"\b[A-Za-z][\w]*(?:-\w+)*-\d[\w-]*", lambda m: m.group(0).replace("-", " "), s)
    s = re.sub(r"(\d)\s*[–-]\s*(\d)", r"\1 to \2", s)  # numeric ranges only: 200–300, 4.3-5.1
    return s.replace("±", "plus or minus ").replace("R²", "R squared").replace("&", "and")


# Common English heteronyms (spelling identical, sound depends on meaning). Extend as needed.
HETERONYMS = {
    "read": "reed (present) / red (past)", "reads": "", "live": "liv (verb) / lyve (adjective: live data, live call)",
    "lives": "livz (verb) / lyvz (plural noun)", "lead": "leed (guide) / led (metal)", "leads": "",
    "close": "kloze (shut) / klohss (near)", "closes": "", "record": "REK-ord (noun) / ri-KORD (verb)",
    "records": "", "present": "PREZ-ent / pri-ZENT", "presents": "", "object": "", "objects": "",
    "project": "PROJ-ect / pro-JECT", "projects": "", "produce": "", "conduct": "", "contract": "",
    "contracts": "", "content": "", "contest": "", "convert": "", "converts": "", "desert": "", "estimate": "",
    "permit": "", "permits": "", "progress": "", "rebel": "", "refuse": "", "subject": "", "tear": "",
    "wind": "", "wound": "", "use": "yooss (noun) / yooz (verb)", "uses": "", "used": "", "row": "",
    "rows": "", "bass": "", "bow": "", "dove": "", "sow": "", "invalid": "", "separate": "", "separates": "",
    "duplicate": "", "duplicates": "", "attribute": "", "attributes": "", "alternate": "", "graduate": "",
    "moderate": "", "deliberate": "", "approximate": "", "advocate": "", "associate": "", "designate": "",
    "insert": "", "inserts": "", "export": "", "exports": "", "import": "", "imports": "", "upset": "",
    "resume": "ri-ZOOM / REZ-oo-may", "polish": "", "routed": "ROO-ted / ROW-ted",
    "estimates": "EST-i-mits (noun) / EST-i-mates (verb)", "excuse": "", "increase": "", "increases": "",
    "decrease": "", "decreases": "", "minute": "MIN-it (time) / my-NYOOT (tiny)",
    "route": "root / rowt", "routes": "", "routing": "",
}
KNOWN_SPOKEN_ACRONYMS = {"CAPA", "NASA", "SKU", "SaaS", "OEM", "ERP", "SAP", "ISO", "FDA", "NCR", "DHR", "RFQ",
                         "CEO", "CFO", "COO", "CCO", "VP", "AI", "UI", "SQL", "PDF", "CNC", "KPI", "ROI", "PO",
                         "IDs", "ID", "OCR", "CMM", "GDPR", "MHRA", "UK", "US", "EU", "IT", "HR", "OEE"}
UNIT_SYMBOLS = r"[/×#@~^|⌀°µ\u00b5]|(?<=\d)x\b|\bmm\b|\bµm\b|\bkg\b|\bmin\b|\bhrs?\b|\bpp\b|\bvs\.?\b|\be\.g\.|\bi\.e\.|\betc\b"
KINDS = ("HETERONYM", "ACRONYM", "CODE", "SYMBOL", "NAME")


def audit(units, rules=(), ok=(), heteronyms=True, lang="en"):
    """units: iterable of (ref, raw_text) or (ref, raw_text, check_heteronyms) or (ref, raw_text, check_heteronyms, lang).
    The heteronym list is English, so it only runs for English units. Returns {kind: [(ref, token, note, context)]}."""
    ok = set(ok)
    # Words written by a project rule's replacement (e.g. "Skeevoh") are deliberate respellings, not new names.
    ok |= {w for _, rep in rules if isinstance(rep, str) for w in re.findall(r"[A-Za-z][A-Za-z0-9'’]*", rep)}
    rows = {k: [] for k in KINDS}
    for unit in units:
        ref, raw = unit[0], unit[1]
        unit_lang = unit[3] if len(unit) > 3 else lang
        check_het = heteronyms and (unit[2] if len(unit) > 2 else True) and (unit_lang or "en") == "en"
        spoken = speakable(raw, rules, unit_lang)
        ctx = lambda m: spoken[max(0, m.start() - 35): m.end() + 35].replace("\n", " ")
        if check_het:
            for m in re.finditer(r"[A-Za-z][A-Za-z'’]*", spoken):
                w = m.group(0)
                # heteronyms are approved per sentence ("word@ref"), never globally: "read" may be fine in one and wrong in the next
                if w.lower() in HETERONYMS and f"{w}@{ref}" not in ok:
                    rows["HETERONYM"].append((ref, w, HETERONYMS[w.lower()] or "check meaning", ctx(m)))
        for m in re.finditer(r"\b[A-Z]{2,}[a-z]?\b", spoken):
            w = m.group(0)
            if w not in ok and w not in KNOWN_SPOKEN_ACRONYMS:
                rows["ACRONYM"].append((ref, w, "spell out or say as word?", ctx(m)))
        for m in re.finditer(r"\b[A-Za-z]+[-_]?\d[\w-]*\b|\b\d+[A-Za-z]+\w*\b", spoken):
            w = m.group(0)
            if w not in ok and not re.fullmatch(r"\d+(st|nd|rd|th|s)", w):
                rows["CODE"].append((ref, w, "how should the ID be read?", ctx(m)))
        for m in re.finditer(UNIT_SYMBOLS, spoken):
            w = m.group(0)
            if w not in ok and w != "%":
                rows["SYMBOL"].append((ref, w, "symbol/unit: spell it out", ctx(m)))
        for m in re.finditer(r"(?<![.!?]\s)(?<!^)\b[A-Z][a-z]{2,}\b", spoken):
            w = m.group(0)
            if w not in ok and w.lower() not in HETERONYMS and w not in KNOWN_SPOKEN_ACRONYMS:
                rows["NAME"].append((ref, w, "proper noun: listen once", ctx(m)))
    # Names: one row per distinct name (first occurrence) to keep the report short
    seen = set()
    rows["NAME"] = [r for r in rows["NAME"] if not (r[1] in seen or seen.add(r[1]))]
    return rows


def write_report(rows, path, title, how_to_fix):
    lines = [f"# Pronunciation audit: {title}", "", how_to_fix, ""]
    total = 0
    for kind, rs in rows.items():
        lines += [f"## {kind} ({len(rs)})", "", "| Ref | Token | Note | Spoken context |", "|---|---|---|---|"]
        lines += [f"| {r} | `{w}` | {n} | …{c.strip()}… |" for r, w, n, c in rs]
        lines.append("")
        total += len(rs)
    lines.append(f"**Unresolved: {total}**")
    open(path, "w").write("\n".join(lines))
    return total


def summary(rows):
    return " | ".join(f"{k}: {len(v)}" for k, v in rows.items()) + f" | Unresolved: {sum(map(len, rows.values()))}"
