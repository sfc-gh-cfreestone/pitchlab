#!/usr/bin/env python3
"""Skill validation checks (2.5.2 / 2.5.3) for every use-case page under app/. Run: python3 scripts/validate.py [page ...]"""
import os, re, sys, glob
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
pages = sys.argv[1:] or sorted(os.path.basename(os.path.dirname(p)) for p in glob.glob("app/*/page.tsx"))
BRAND = re.compile(r"Snowflake|Cortex|Horizon|Snowpipe|Snowpark|Time Travel|Dynamic Table|Secure Share|Zero.Copy|Marketplace|claude|llama|mistral", re.I)
IDENT = re.compile(r"[A-Z_]*(CORTEX|HORIZON|SNOWPIPE)[A-Z_]*")

def visible_strings(src):
    # JSX text between tags and string literals; drop identifiers like COMPOSITE_CORTEX_SCORE / COMPANY_DEMO_DB
    out = []
    for m in re.finditer(r">([^<>{}]+)<", src):
        out.append(m.group(1))
    for m in re.finditer(r"([\"'`])((?:(?!\1).){2,200})\1", src):
        out.append(m.group(2))
    return [IDENT.sub("", s) for s in out]

problems = 0
for p in pages:
    files = glob.glob(f"app/{p}/*.tsx")
    if not files:
        print(f"[{p}] MISSING"); problems += 1; continue
    srcs = {f: open(f).read() for f in files}
    allsrc = "\n".join(srcs.values())
    for f, s in srcs.items():
        for v in visible_strings(s):
            if BRAND.search(v) and "_DEMO_DB" not in v and "SELECT" not in v.upper():
                print(f"[{p}] branding? {f}: {v.strip()[:110]}"); problems += 1
        if re.search(r"Ask.{0,10}AI|Ask Cortex", s):
            print(f"[{p}] ask-AI pattern in {f}"); problems += 1
        if re.search(r"currentStep|next_step", s):
            print(f"[{p}] step state in {f}"); problems += 1
        if '"use server"' in s:
            print(f"[{p}] 'use server' in component {f}"); problems += 1
    charts = len(re.findall(r"<(AreaChart|BarChart|LineChart|PieChart|ScatterChart|ComposedChart|RadialBarChart)\b", allsrc))
    clicks = len(re.findall(r"onClick|onSubmit", allsrc))
    ai = "generateInsight" in allsrc or any("generateInsight" in open(a).read() for a in glob.glob("lib/actions/*.ts"))
    print(f"[{p}] files={len(files)} charts={charts} interactions={clicks} AutoRefresh={'AutoRefresh' in allsrc} AiCard={'AiCard' in allsrc} force-dynamic={'force-dynamic' in srcs.get(f'app/{p}/page.tsx', '')}")
    if charts == 0 or clicks == 0: problems += 1

for a in glob.glob("lib/actions/*.ts"):
    for i, line in enumerate(open(a), 1):
        if "${" in line and re.search(r"\b(SELECT|INSERT|UPDATE|DELETE|CALL|WHERE|FROM)\b", line, re.I):
            if not re.search(r"\$\{(DB|SCHEMA|T|TBL|VIEW|view|table|tbl|src|ns|N|limit|max|Math)", line):
                print(f"[sql] interpolation? {a}:{i}: {line.strip()[:120]}")
print("problems:", problems)
