#!/usr/bin/env python3
"""Extract a PitchLab demo script HTML into a draft steps JSON: one step per demo-step, SAY split into
sentences (one beat each), with the ON SCREEN text and click cues kept as hints for authoring actions.
Works for scripts in any demo language: the field labels ("ON SCREEN:", "À L'ÉCRAN :", "SAY:", "À DIRE :", ...)
and cue words ([CLICK: ...], [CLIC : ...], [ONGLET : ...], [SÉLECTION : ...], ...) are recognised generically,
including right-to-left scripts ("<strong>לומר:</strong>", [לחיצה: אישור]), which have no upper case.
Usage: python3 extract_script.py <demo_script.html> <out_draft.json>
"""
import html, json, re, sys

src, dst = sys.argv[1], sys.argv[2]
text = open(src, encoding="utf-8").read()

UP = "A-ZÀ-ÖØ-ÞŒĄĆČĎĘĚĞİŁŃŇŐŘŚŞŠŤŰŹŻŽ"  # upper-case letters incl. accented Latin (Polish, Turkish, Czech...)
RTL = "\u0590-\u05ff\u0600-\u06ff"  # Hebrew and Arabic letters: no upper case, so they are matched by script
# The builder writes each field label in bold ("<strong>SAY:</strong>", "<strong>לומר:</strong>"): a short bold
# phrase ending in a colon at the start of a field is its label, in any language.
BOLD_LABEL = re.compile(r"^\s*(?:<strong>[^<:]{1,30}:\s*</strong>|<strong>[^<:]{1,30}</strong>\s*:)\s*")
# A field label is a short upper-case phrase ending in a colon, e.g. "SAY:", "ON SCREEN:", "À DIRE :", "À L'ÉCRAN :".
LABEL = re.compile(rf"^[{UP}][{UP}'’ ]{{1,28}}\s?:\s*")
# Step headers: "Step 3: ...", "Étape 3 : ...", "Paso 3: ...", "Schritt 3: ...".
STEP_NO = re.compile(r"^\S+\s+\d+\s*:\s*")
# Click cues: any bracketed upper-case cue word, e.g. [CLICK: Save], [CLIC : Approuver], [ONGLET : Paniers], [SELECT: x].
CUE = re.compile(rf"\[(?:[{UP}][{UP}'’ ]{{1,20}}|[{RTL}][{RTL}'’\"״ ]{{0,20}})\s?:[^\]]*\]")
QUOTES = "\"“”«»„‟‹› \u00a0\u202f"


def field(block, cls):
    m = re.search(r'class="' + cls + r'"[^>]*>([\s\S]*?)</div>', block)
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", BOLD_LABEL.sub("", m.group(1)))).split()) if m else ""


steps = []
# any demo-step variant (e.g. class="demo-step context"), in document order
for i, block in enumerate(re.split(r'class="demo-step(?:\s[^"]*)?"', text)[1:], 1):
    title = STEP_NO.sub("", field(block, "step-header"))
    screen = LABEL.sub("", field(block, "screen-action"))
    say = LABEL.sub("", field(block, "narration")).strip().strip(QUOTES).strip()
    # Split into sentences but keep short fragments with their neighbour
    parts = [p.strip() for p in re.split(rf"(?<=[.!?…\u061f\u06d4])\s+(?=[{UP}{RTL}£€$₪0-9\"'«“+−-])", say) if p.strip()]
    beats, buf = [], ""
    for p in parts:
        buf = (buf + " " + p).strip()
        if len(buf.split()) >= 8:
            beats.append({"say": buf.strip(QUOTES), "actions": []})
            buf = ""
    if buf:
        (beats[-1].__setitem__("say", beats[-1]["say"] + " " + buf.strip(QUOTES)) if beats else beats.append({"say": buf.strip(QUOTES), "actions": []}))
    steps.append({"step": i, "title": title, "screen": screen,
                  "cues": CUE.findall(screen), "beats": beats})

json.dump(steps, open(dst, "w"), indent=1, ensure_ascii=False)
print(f"{len(steps)} steps, {sum(len(s['beats']) for s in steps)} beats, "
      f"{sum(len(s['cues']) for s in steps)} click cues -> {dst}")
