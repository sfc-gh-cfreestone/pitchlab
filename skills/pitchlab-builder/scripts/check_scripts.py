#!/usr/bin/env python3
"""Demo script checks (SKILL 3.5 two-class claim rule + 3.7 anchor coverage gate + 3.2.1 structure gate).

Run from the app folder:  python3 scripts/check_scripts.py [--structure-only]
Reads demo_scripts/VERIFIED_FACTS.md, VERIFIED_UI_MANIFEST.md, DISCOVERY_ANCHORS.md, BUILD_PLAN.md
and every demo_scripts/demo_script_*.html. Exit code 1 if any gate fails.
--structure-only runs just the 3.2.1 structure gate (used by pitchlab-demo-recorder before a recording).
"""
import glob, html, os, re, sys

D = "demo_scripts"
THRESHOLD = 1.0  # every script carries 100% of the anchors tagged for it (3.7)
STRUCTURED = ("business", "expert")  # 3.2.1: overview + an intro before every use case
GLOSSARY = ("business",)  # 3.2.1: the business script explains each industry term once
LEGACY = {"layman": "business"}  # older demos named the business script "layman"
FRAMED = ("executive",)  # 3.2.1: 2-3 sentences of company framing only (one overview step, first)
STRUCTURE_ONLY = "--structure-only" in sys.argv[1:]


def read(name):
    p = os.path.join(D, name)
    return open(p, encoding="utf-8").read() if os.path.exists(p) else ""


def script_text(path):
    t = re.sub(r"<style[\s\S]*?</style>", "", open(path, encoding="utf-8").read())
    return html.unescape(re.sub(r"<[^>]+>", " ", t))


def parse_anchors(md):
    rows = []
    for line in md.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 7 or not re.match(r"^A\d+$", cells[0]):
            continue
        rows.append({"id": cells[0], "type": cells[1], "anchor": cells[2],
                     "phrases": [p.strip().lower() for p in cells[3].split("/") if p.strip()],
                     "scripts": [LEGACY.get(s.strip().lower(), s.strip().lower()) for s in cells[6].split(",")]})
    return rows


def script_name(path):
    """demo_script_<name>.html -> name, mapping legacy names (layman -> business)."""
    n = os.path.basename(path)[len("demo_script_"):-5]
    return LEGACY.get(n, n)


def check_structure(paths):
    """3.2.1 gate. Steps are tagged by the script writer, so the check works in any demo language:
    <div class="demo-step" data-kind="overview">, <div class="demo-step" data-kind="uc-intro" data-uc="UC1">,
    and (business) <span class="glossary">term: plain-language meaning</span> inside the narration."""
    plan = open("BUILD_PLAN.md", encoding="utf-8").read() if os.path.exists("BUILD_PLAN.md") else ""
    ucs = list(dict.fromkeys(re.findall(r"^\|\s*(UC\d+)\s*\|", plan, re.M)))
    bad = False
    print("== 3. Structure (3.2.1: company overview, intro before every use case, business glossary)")
    if not ucs:
        print("  WARNING: no UC rows found in BUILD_PLAN.md; use-case intro coverage not checked")
    for f in paths:
        name = script_name(f)
        if name not in STRUCTURED + FRAMED:
            continue
        raw = open(f, encoding="utf-8").read()
        steps = re.findall(r'<div class="demo-step"([^>]*)>', raw)
        kinds = [re.search(r'data-kind="([^"]+)"', s) for s in steps]
        kinds = [k.group(1) if k else "" for k in kinds]
        overview_lead = 0
        for k in kinds:
            if k != "overview":
                break
            overview_lead += 1
        intros = set(re.findall(r'data-kind="uc-intro"[^>]*data-uc="(UC\d+)"', raw)) | \
            set(re.findall(r'data-uc="(UC\d+)"[^>]*data-kind="uc-intro"', raw))
        problems = []
        if name in FRAMED:
            if overview_lead < 1:
                problems.append("does not open with a data-kind=\"overview\" step (2-3 sentences of company framing)")
            print(f"  {name}: " + ("PASS" if not problems else "FAIL"))
            for p in problems:
                print("      " + p)
            bad |= bool(problems)
            continue
        if overview_lead < 2:
            problems.append(f"opens with {overview_lead} overview step(s), need 2-3 data-kind=\"overview\" steps first")
        missing = [u for u in ucs if u not in intros]
        if missing:
            problems.append("no data-kind=\"uc-intro\" step for " + ", ".join(missing))
        if name in GLOSSARY and not re.search(r'class="glossary"', raw):
            problems.append("no <span class=\"glossary\"> lines (the business script explains each industry term once)")
        print(f"  {name}: " + ("PASS" if not problems else "FAIL"))
        for p in problems:
            print("      " + p)
        bad |= bool(problems)
    return bad


scripts = sorted(glob.glob(os.path.join(D, "demo_script_*.html")))
if not scripts:
    sys.exit("no demo_scripts/demo_script_*.html found")
if STRUCTURE_ONLY:
    sys.exit(1 if check_structure(scripts) else 0)

facts = read("VERIFIED_FACTS.md") + read("VERIFIED_UI_MANIFEST.md")
anchors_md = read("DISCOVERY_ANCHORS.md")
anchors = parse_anchors(anchors_md)
ref = (facts + anchors_md).replace(",", "")
if not anchors:
    print("WARNING: no anchors parsed from DISCOVERY_ANCHORS.md (coverage gate skipped)")

num = re.compile(r"€?\d[\d,]*(?:\.\d+)?\s?(?:[KMkm%]|bn)?")
failed = False

print("== 1. Unverified figures (must be 0)")
for f in scripts:
    text = script_text(f)
    bad = set()
    for m in num.finditer(text):
        core = re.sub(r"[^\d.]", "", m.group(0).replace(",", "")).rstrip(".")
        if len(core.replace(".", "")) < 2 or core in ref:
            continue
        ctx = text[max(0, m.start() - 40): m.end() + 20]
        if re.search(r"Step\s*\d|Duration|\d+\s*(min|minutes|seconds|sec)\b", ctx, re.I):
            continue
        bad.add(f"{m.group(0).strip()!r} ...{' '.join(ctx.split())}...")
    print(f"  {os.path.basename(f)}: {len(bad)}")
    for b in sorted(bad)[:20]:
        print("     ", b)
    failed |= bool(bad)

if anchors:
    print("\n== 2. Anchor coverage")
    names = {script_name(f): script_text(f).lower() for f in scripts}
    print("  " + "ID".ljust(5) + "".join(n[:10].ljust(11) for n in names))
    totals = {n: [0, 0] for n in names}
    for a in anchors:
        row = "  " + a["id"].ljust(5)
        for n, text in names.items():
            due = "all" in a["scripts"] or n in a["scripts"]
            hit = any(p in text for p in a["phrases"])
            if due:
                totals[n][1] += 1
                totals[n][0] += hit
            row += ("ok" if hit else ("MISSING" if due else "-")).ljust(11)
        print(row + "  " + a["anchor"][:60])
    print()
    for n, (hit, due) in totals.items():
        need = THRESHOLD
        cov = hit / due if due else 1.0
        status = "PASS" if cov >= need else "FAIL"
        failed |= status == "FAIL"
        print(f"  {n}: {hit}/{due} ({cov:.0%}, need {need:.0%}) {status}")

print()
failed |= check_structure(scripts)

sys.exit(1 if failed else 0)
