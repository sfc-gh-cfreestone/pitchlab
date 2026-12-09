"""Shared pronunciation rules and audit for the narration skills (pitchlab-demo-recorder, pitchlab-slides-recorder).

edge-tts ignores SSML phonemes, so pronunciation is fixed by rewriting the text before it is voiced:
  speakable(text, rules, lang)  -> the exact string the voice receives (project rules first, then the built-ins)
  audit(units, rules, ok, lang) -> rows of words the voice may get wrong, with spoken context
  write_report(...)             -> markdown report; returns the unresolved count
Project rules are [[regex, replacement], ...] ("pronounce"); approvals are exact tokens ("pronounce_ok").
Heteronyms are approved per sentence as "word@<ref>", never as a bare word.
Built-in rewrites are per language: English and French (hand-tuned), German, Spanish, Italian, Portuguese, Dutch,
Polish, Swedish, Danish, Norwegian, Finnish, Turkish, Hebrew and Arabic (LANG_PACKS: every PitchLab language); any other language gets the language-neutral rewrites only (IDs, direction marks),
never English words. lang_of(voice) maps an edge-tts voice to its language.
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
    lang = m.group(1) if m else "en"
    return {"nb": "no", "nn": "no"}.get(lang, lang)  # Norwegian voices are nb-NO; PitchLab calls the language "no"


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


# Per-language number and amount rewrites for the languages without a hand-tuned function.
# comma: the language writes decimals with a comma (4,8), so 1.234.800 / 1 234 800 is one number; decimal: the word, used only
# before a scale (4,8 Mio. € -> "4 Komma 8 Millionen Euro"), since the voices read plain decimals correctly;
# of: the word between a scale and a currency ("millones de euros"); scales: K/M/B and their local abbreviations.
LANG_PACKS = {
    "de": dict(comma=True, decimal="Komma", of="", to="bis", minus="minus", pm="plus minus", amp="und", r2="R Quadrat",
               cur={"€": "Euro", "$": "Dollar", "£": "Pfund", "₪": "Schekel", "CHF": "Franken"},
               scales={"Tsd.": "Tausend", "Mio.": "Millionen", "Mrd.": "Milliarden", "K": "Tausend", "k": "Tausend",
                       "M": "Millionen", "Mio": "Millionen", "Mrd": "Milliarden", "Bn": "Milliarden", "B": "Milliarden"}),
    "es": dict(comma=True, decimal="coma", of="de", to="a", minus="menos", pm="más o menos", amp="y", r2="R cuadrado",
               cur={"€": "euros", "$": "dólares", "£": "libras", "₪": "séqueles"},
               scales={"K": "mil", "k": "mil", "M": "millones", "MM": "millones", "Bn": "mil millones", "B": "mil millones"}),
    "it": dict(comma=True, decimal="virgola", of="di", to="a", minus="meno", pm="più o meno", amp="e", r2="R quadro",
               cur={"€": "euro", "$": "dollari", "£": "sterline", "₪": "shekel"},
               scales={"K": "mila", "k": "mila", "Mln": "milioni", "mln": "milioni", "M": "milioni",
                       "Mld": "miliardi", "mld": "miliardi", "Bn": "miliardi", "B": "miliardi"}),
    "pt": dict(comma=True, decimal="vírgula", of="de", to="a", minus="menos", pm="mais ou menos", amp="e", r2="R quadrado",
               cur={"€": "euros", "$": "dólares", "£": "libras", "R$": "reais", "₪": "shekels"},
               scales={"K": "mil", "k": "mil", "M": "milhões", "Bn": "mil milhões", "B": "mil milhões"}),
    "nl": dict(comma=True, decimal="komma", of="", to="tot", minus="min", pm="plus of min", amp="en", r2="R kwadraat",
               cur={"€": "euro", "$": "dollar", "£": "pond", "₪": "sjekel"},
               scales={"K": "duizend", "k": "duizend", "mln": "miljoen", "M": "miljoen", "mld": "miljard",
                       "Bn": "miljard", "B": "miljard"}),
    "pl": dict(comma=True, decimal="przecinek", of="", to="do", minus="minus", pm="plus minus", amp="i", r2="R kwadrat",
               cur={"€": "euro", "$": "dolarów", "£": "funtów", "zł": "złotych", "PLN": "złotych"},
               scales={"tys.": "tysięcy", "K": "tysięcy", "k": "tysięcy", "mln": "milionów", "M": "milionów",
                       "mld": "miliardów", "Bn": "miliardów", "B": "miliardów"}),
    "sv": dict(comma=True, decimal="komma", of="", to="till", minus="minus", pm="plus minus", amp="och", r2="R i kvadrat",
               cur={"€": "euro", "$": "dollar", "£": "pund", "kr": "kronor", "SEK": "kronor"},
               scales={"K": "tusen", "k": "tusen", "milj.": "miljoner", "mn": "miljoner", "M": "miljoner",
                       "mdr": "miljarder", "md": "miljarder", "Bn": "miljarder", "B": "miljarder"}),
    "da": dict(comma=True, decimal="komma", of="", to="til", minus="minus", pm="plus minus", amp="og", r2="R i anden",
               cur={"€": "euro", "$": "dollar", "£": "pund", "kr.": "kroner", "kr": "kroner", "DKK": "kroner"},
               scales={"K": "tusind", "k": "tusind", "mio.": "millioner", "mio": "millioner", "M": "millioner",
                       "mia.": "milliarder", "mia": "milliarder", "Bn": "milliarder", "B": "milliarder"}),
    "no": dict(comma=True, decimal="komma", of="", to="til", minus="minus", pm="pluss minus", amp="og", r2="R i andre",
               cur={"€": "euro", "$": "dollar", "£": "pund", "kr": "kroner", "NOK": "kroner"},
               scales={"K": "tusen", "k": "tusen", "mill.": "millioner", "mill": "millioner", "M": "millioner",
                       "mrd.": "milliarder", "mrd": "milliarder", "Bn": "milliarder", "B": "milliarder"}),
    # Finnish ranges stay as written: the right case for "70–80" depends on the sentence, which the voice handles.
    "fi": dict(comma=True, decimal="pilkku", of="", to="", minus="miinus", pm="plus miinus", amp="ja", r2="R toiseen",
               cur={"€": "euroa", "$": "dollaria", "£": "puntaa"},
               scales={"t.": "tuhatta", "K": "tuhatta", "k": "tuhatta", "milj.": "miljoonaa", "M": "miljoonaa",
                       "mrd.": "miljardia", "Bn": "miljardia", "B": "miljardia"}),
    "tr": dict(comma=True, decimal="virgül", of="", to="ile", minus="eksi", pm="artı eksi", amp="ve", r2="R kare",
               cur={"₺": "lira", "TL": "lira", "€": "avro", "$": "dolar", "£": "sterlin"},
               scales={"bin": "bin", "K": "bin", "k": "bin", "mn": "milyon", "M": "milyon",
                       "mlr": "milyar", "Bn": "milyar", "B": "milyar"}),
    "he": dict(comma=False, decimal="", of="", to="עד", minus="מינוס", pm="פלוס מינוס", amp="ו", r2="R בריבוע",
               cur={"₪": "שקלים", "€": "אירו", "$": "דולר", "£": "פאונד"},
               scales={"K": "אלף", "k": "אלף", "M": "מיליון", "Bn": "מיליארד", "B": "מיליארד"}),
    "ar": dict(comma=False, decimal="", of="", to="إلى", minus="سالب", pm="زائد أو ناقص", amp="و", r2="R تربيع",
               cur={"€": "يورو", "$": "دولار", "£": "جنيه إسترليني", "﷼": "ريال", "₪": "شيكل"},
               scales={"K": "ألف", "k": "ألف", "M": "مليون", "Bn": "مليار", "B": "مليار"}),
}
RTL_LANGS = {"he", "ar"}
# Invisible direction marks copied from PowerPoint or HTML (LRM, RLM, embeddings, isolates, ALM). The voice gains
# nothing from them and they can split a number from its unit, so every language drops them before voicing.
BIDI_MARKS = re.compile("[\u200e\u200f\u202a-\u202e\u2066-\u2069\u061c]")
ID_RE = r"\b[A-Za-z][\w]*(?:-\w+)*-\d[\w-]*"


def _ids(s):
    # IDs such as JOB-2026-0334 or OEM-PRG-2026-114 are read as "JOB 2026 0334", never "2026 to 0334"
    return re.sub(ID_RE, lambda m: m.group(0).replace("-", " "), s)


def _pack(s, k):
    """Amounts, scales, ranges and signs in one LANG_PACKS language."""
    if k["comma"]:  # 1.234.800 -> 1234800 (also space-grouped 1 234 800)
        s = re.sub(r"\b\d{1,3}(?:\.\d{3})+(?![\d,.]*\d)", lambda m: m.group(0).replace(".", ""), s)
        s = re.sub(r"(?<=\d)[ \u00a0\u202f](?=\d{3}(?!\d))", "", s)
        s = re.sub(r"(?<=\d)[ \u00a0\u202f](?=\d{3}(?!\d))", "", s)
    syms = sorted(k["cur"], key=len, reverse=True)
    scales = sorted(k["scales"], key=len, reverse=True)
    # An alphabetic symbol or scale must end the word: "kr" is not the start of "kronor", "M" not of "MB".
    word_end = lambda x: re.escape(x) + (r"(?![^\W\d_])" if x[-1].isalpha() else "")
    sym_re = "|".join(map(word_end, syms))
    sc_re = "|".join(map(word_end, scales))
    dec = r"[.,]" if k["comma"] else r"\."
    amount = re.compile(rf"(?<!\w)(?:(?P<pre>{sym_re})\s?)?(?P<num>\d+(?:{dec}\d+)?)\s?(?P<sc>{sc_re})?\s?(?P<post>{sym_re})?")

    def say(m):
        cur = m.group("pre") or m.group("post")
        sc = m.group("sc")
        if not cur and not sc:
            return m.group(0)
        if m.group("pre") and m.group("post"):
            return m.group(0)  # two symbols: not an amount we understand, leave it to the voice
        num = re.sub(r"[.,]0+$", "", m.group("num"))  # 94,0 M -> 94
        if sc and k["decimal"] and "," in num:
            num = num.replace(",", f" {k['decimal']} ")
        words = [num]
        if sc:
            words.append(k["scales"][sc])
        if cur:
            if sc and k["of"]:
                words.append(k["of"])
            words.append(k["cur"][cur])
        tail = " " if m.group(0).endswith(" ") else ""
        return " ".join(words) + tail

    s = amount.sub(say, s)
    # Unicode minus only (a hyphen may be a dash). A letter before it is fine: Hebrew prefixes attach (ב−28%).
    s = re.sub(r"(?<!\d)−(?=\d)", k["minus"] + " ", s)
    s = _ids(s)
    if k["to"]:
        s = re.sub(r"(\d)\s*[–-]\s*(\d)", rf"\1 {k['to']} \2", s)  # numeric ranges only: 70-80 %
    s = s.replace("±", k["pm"] + " ").replace("R²", k["r2"])
    return re.sub(r"\s&\s", f" {k['amp']} ", s)


def speakable(s, rules=(), lang="en"):
    """Apply project rules (on the raw text), then the built-in rewrites for the narration language."""
    s = BIDI_MARKS.sub("", s)
    for pat, rep in list(rules) + BUILTIN:
        s = re.sub(pat, rep, s)
    lang = lang or "en"
    if lang == "fr":
        return _french(s)
    if lang in LANG_PACKS:
        return _pack(s, LANG_PACKS[lang])
    if lang != "en":
        return _ids(s)  # unknown language: no English words in its narration
    for sym, word in CURRENCY.items():
        s = re.sub(re.escape(sym) + r"(\d+(?:\.\d+)?)M\b", rf"\1 million {word}", s)
        s = re.sub(re.escape(sym) + r"(\d+(?:\.\d+)?)K\b", rf"\1 thousand {word}", s)
        s = re.sub(re.escape(sym) + r"(\d+(?:\.\d+)?)B\b", rf"\1 billion {word}", s)
    s = _ids(s)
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
        if unit_lang in RTL_LANGS:
            # The voice reads Latin-script words (Snowflake, Dynamic Tables) with its own phonetics: listen once, or
            # respell in the narration's script with a project rule.
            for m in re.finditer(r"(?<![A-Za-z])[A-Za-z][A-Za-z'’]+", spoken):
                w = m.group(0)
                if w not in ok and w not in KNOWN_SPOKEN_ACRONYMS and not re.fullmatch(r"[A-Z]{2,}[a-z]?", w):
                    rows["NAME"].append((ref, w, f"Latin-script word in {unit_lang} narration: listen once", ctx(m)))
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
