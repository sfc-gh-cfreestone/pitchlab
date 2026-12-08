---
name: pitchlab-builder
description: "Turn your demo spec PRD into a React web app running on Snowflake."
---

# PitchLab Builder

> **Paths:** `$SKILL_DIR` below is the base directory shown when this skill loads ("Base directory for this skill: ..."). The shared helpers are in `$SKILL_DIR/../pitchlab-shared/`. This works whether the skill is installed on its own, from the catalog or inside the pitchlab plugin.

Build a functional, customer-branded business application from a PitchLab PRD. The app is a Next.js 15 React application deployed as a Snowflake Application Service (SAR) via `snow app deploy`. It looks like an operational tool the customer would use daily — zero Snowflake branding, no technology panels, no feature explanations. All Snowflake value messaging lives in rich demo scripts that the SE narrates over the business app.

## Core Philosophy

**The app IS the proof.** When a CFO opens a Margin Control Room and sees markdown risk drop by 4.2M EUR after an AI recommendation, that IS the Snowflake demo. You don't need a panel labelled "Cortex AI" — the presenter explains what's happening underneath while the audience sees business results on screen.

| Principle | Rule |
|---|---|
| **Zero Snowflake visibility** | The words "Snowflake", "Cortex", "Horizon", "Time Travel", "Dynamic Table", "Secure Share" never appear in the app UI. |
| **Functional dashboard** | Every page looks like a tool the primary persona would open daily. Tabs, filters, entity selectors drive content. No step buttons, no progressive disclosure. |
| **AI is a business action** | AI buttons describe what they DO for the user ("Recommend Reallocation", "Draft Funding Narrative", "Explain This Alert"), never the technology ("Ask Cortex AI"). |
| **Talk track carries the tech** | Demo scripts are the PRIMARY vehicle for Snowflake feature messaging. The presenter narrates technology while the audience sees business outcomes. |
| **Charts over tables** | Every page leads with rich Recharts/Nivo visualizations. Tables are supporting detail, never the primary view. |

---

## RELIABILITY RULES: NEVER WAIT SILENTLY (read first)

The user cannot see tool output. A command that waits on a hidden prompt looks like a frozen build (one build sat 2.5 hours on a create-next-app question).

1. **No interactive commands, ever.** Every CLI call must pass `--yes`/`-y`, run with `CI=1`, and close stdin (`< /dev/null`). Never run `create-next-app`, `npm init`, `shadcn init`, `snow init`, or anything else that can ask a question. Use `scripts/bootstrap.sh` for scaffolding.
2. **Every bash call sets `timeout_ms`:** install/scaffold 900000, build 600000, `snow app deploy` 900000, SQL loads 600000. Long commands write to a log (`> .build-logs/<step>.log 2>&1`) so progress can be read back.
3. **Watchdog:** if a command returns no new output for 2 minutes, stop it, show the user the last 20 log lines in one sentence of context, fix the cause, and retry once non-interactively. Never just wait.
4. **Heartbeats:** post a one-line status at every phase boundary and at least every 5 minutes of wall time, e.g. `Seeding UC4 data (3/6) - 4 of 5 tables loaded. ~95 min remaining.`
5. **Background agents:** when waiting on page agents, poll `agent_output` with `timeout_ms` of 300000 maximum and report which agents finished after each poll.

---

## Invocation

The user will provide a PRD file (markdown) or paste PRD content, then say something like:
- "Build this PRD" / "pitchlab react demo"
- "Build the demo from this PRD"
- "Build SAR demo"

---

## PHASE 1: PRD PARSING

### 1.1 Extract from PRD

Parse the PRD and extract:

1. **Company name** — from the PRD title
2. **PRD mode** — from the `<!-- PRD_MODE: demo|full -->` marker on line 1 (or the title: "Demo PRD" = demo, "POC App PRD" = full). No marker = treat as demo. See 1.4.
3. **Brand accent colour** — infer from their website (inspect CSS) or industry default. Specify hex code.
4. **Use cases** — each UC section with:
   - Title and business outcome (quantified)
   - Primary persona (who would use this tool daily?)
   - Story arc steps (already tagged [SCREEN] and [NARRATE] in PitchLab PRDs)
   - Demo data required
5. **Consolidated data specification** — table definitions, relationships, seeding rules
6. **Technical requirements** — routes, components, Snowflake features
7. **Discovery insights** — signals from meetings to reflect in the demo. These feed the DISCOVERY_ANCHORS list (1.1b), not just the page design.
8. **Constraints** — things to avoid, time constraints
9. **Industry/sector** — from Company Overview
10. **WOW moments** — every WOW moment per UC (trigger, before/after, hero record, AI output, "so what"). These are the acceptance criteria for the build.
11. **Build Plan (section 9)** — the PRD's Cortex Code minutes per UC, used as the starting ETA.
12. **Demo language** — from the `Demo language: <Name> (<code>)[, right-to-left]` line in the PRD header. No line = English. A PRD written in another language without the line still means that language: use it. See 3.10.

### 1.1b Discovery Anchors (MANDATORY, feeds the demo scripts)

The app shows business results; the scripts win the room by playing the customer's own story back to them. Those lines live in the PRD's **Discovery Insights**, **Success Criteria**, **Target Audience / stakeholder table** and **Demo Objective** sections, and most of them never appear on screen. Extract them now so they cannot be lost later.

Write `demo_scripts/DISCOVERY_ANCHORS.md`, one row per anchor:

| ID | Type | Anchor (verbatim or near-verbatim) | Key phrase | Source (PRD line) | Lands on (UC / step) | Scripts |
|---|---|---|---|---|---|---|
| A1 | Frame | 60% of revenue across three OEMs; two qualifications lost to "more mature quality data capability" | 60% | L77 | Opening + close | all |
| A2 | Stakeholder test | Head of Quality: yield model reruns every shift without her; a second analyst can run it | every shift | L57, L86 | UC4 advisory step | business, expert |
| A3 | Before/after | Trace takes 2-3 days today; target under one hour | under an hour | L83 | UC4 DHR step | all |

The **Key phrase** is a short, distinctive string the coverage check (3.7) greps for (case-insensitive; use `/` to give alternatives, e.g. `under an hour/under one hour`). **Scripts** is `all` or a comma list of `business, expert, executive`. Every script must carry 100% of the anchors tagged for it (3.7), so tag deliberately: if an anchor does not suit an audience (e.g. a technical deal gate for the business), leave that script out of its Scripts column and say why in the anchor row, rather than tagging it and dropping it later.

Types to capture (aim for 10-20 anchors):
- **Frame**: the opening/closing business story and the strategic risk.
- **Customer figure**: every number the customer stated (cost, time, %, volume, value case).
- **Before/after**: today's pain vs the target state.
- **Stakeholder test**: one per named stakeholder, taken from the Success Criteria (what must they say or accept before leaving the room).
- **Deal gate**: security, residency, validation, architecture non-negotiables.
- **Deadline**: every dated event driving urgency.
- **Next step**: the agreed close (e.g. scoped PoV).
- **Positioning**: competitive framing to use (and names never to say).

Tag every anchor with the UC step where it naturally lands, and which scripts must carry it (executive gets Frame, money, deadlines and next step only).

### 1.2 Persona Identification

For EACH use case, identify the **primary daily user** — the person who would open this dashboard every morning:

| UC Type | Likely Persona | Dashboard Purpose |
|---|---|---|
| Revenue/growth | CMO, Head of Marketing | Monitor cross-brand metrics, campaign performance |
| Cost/inventory | CFO, Supply Chain Director | Track exposure, forecast accuracy, margin impact |
| Operational/engineering | Head of Data Engineering, CTO | Monitor pipeline health, platform status |
| Compliance/governance | DPO, Compliance Officer | Monitor access health, audit trails, SAR queue |
| Forecasting/demand | Merchandising Lead, Demand Planner | View predictions, accept recommendations, allocate |

The page is designed FOR this persona. It shows what they need to do their job.

### 1.3 Confirmation

Present a compact summary:

```
PRD parsed: [Company Name]
Use Cases: [N] identified
- UC1: [Title] — Persona: [Role] — Route: /[slug]
- UC2: [Title] — Persona: [Role] — Route: /[slug]
...
Data Tables: [N] tables
Discovery anchors: [N] (frame, [n] customer figures, [n] stakeholder tests, [n] deal gates, [n] deadlines)
  - A1 [Frame]: ...   (list all, one line each, so the user can correct them before anything is built)
Demo language: [Name] ([code])[, right-to-left]
Tech Stack: Next.js 15, Tailwind, shadcn/ui, Recharts
Deployment: SAR via snow app deploy

Ready to build. Proceed?
```

### 1.4 Mode Handling and Scope Budget

**WOW moments are never cut, in either mode. Breadth is what gets cut.**

| | WOW Demo (`demo`) | Full App / POC (`full`) |
|---|---|---|
| Pages | ONE persona page per UC (`/<uc-slug>`), up to 3 tabs, plus landing page | Route map from section 8 (list/detail/forms) |
| Tables | Max 5 per UC, about 25 total, shared dimensions reused | Full section 7 model |
| Forms | Only where the form IS the WOW moment (approve/override) | All specified forms via server actions |
| Target build | About 20-30 Cortex Code minutes per UC | Section 9 estimate |

- **Demo PRD over budget** (more than 1 route per UC, or more than 30 tables): do NOT ask. Build to the demo budget automatically. Fold extra routes into tabs, drop admin/settings/CRUD trees, merge tables. Keep every WOW moment and hero record. Tell the user in one line what was folded.
- **Full PRD:** offer two options with `ask_user_question`: (a) **"WOW slice first"** (recommended): build the demo-budget version of every UC, deploy, then extend with the remaining routes as phase 2; or (b) full build in one go (state the ETA from section 9).
- **WOW acceptance criteria:** list every WOW moment as a todo item. A UC is not done until each WOW moment is clickable in the deployed app, shows the hero record, and produces the stated before/after change. Verify via the UI manifest (Phase 3).

### 1.5 Build Plan Card (MANDATORY before any build step)

Write `BUILD_PLAN.md` in the app folder and show it to the user:

```
# [Company] demo build plan  (mode: demo, ETA ~2h 30m)
| UC | Page | Tables | WOW moment(s) | Est. min | Status |
|---|---|---|---|---|---|
| UC1 | /claims-triage | 4 | Auto-triage of hero claim CLM-20931 | 25 | pending |
...
## Phases
| Phase | Est. min | Status |
| Scaffold (bootstrap.sh) | 2 | pending |
| Snowflake objects + data | 30 | pending |
| Pages (parallel agents) | 60 | pending |
| Build + deploy | 15 | pending |
| Demo scripts + spot-check | 25 | pending |
## Resources (for cleanup)
DB [COMPANY]_DEMO_DB, WH [COMPANY]_DEMO_WH, APP [COMPANY]_DEMO (no compute pool: App Runtime chooses compute)
## Log
- 10:02 scaffold done (38s)
```

Rules:
- **Mirror it as a live todo list** (`system_todo_write`): one item per phase plus one item per UC for data, one per UC for its page, and one per WOW moment for verification. Mark items done the moment they finish.
- **Update `BUILD_PLAN.md`** status and the Log section after every step. This is the resume point: if the build is cancelled or the session ends, a re-run reads `BUILD_PLAN.md` and skips steps marked done.
- **Write `setup/CLEANUP.sql` immediately** (DROP APPLICATION SERVICE / COMPUTE POOL / WAREHOUSE / DATABASE for the names above, IF EXISTS), so a cancelled build is always one command to tear down.
- **Checkpoint:** after data is loaded and the app shell (landing page + banner) is deployed, tell the user the URL and remaining ETA, then continue unless they stop you.
- Recalculate the ETA at each phase boundary from actual times and include it in the heartbeat.

## PHASE 1.6: STEP CLASSIFICATION

**Critical phase.** For each story arc step in every UC, classify it as:

| Type | Description | Where It Goes |
|---|---|---|
| **APP** | Data the user would see in a real tool: KPIs, charts, tables, entity details, status indicators | Built into the React page |
| **ACTION** | A live interaction producing a visible business result: generate report, accept recommendation, run analysis | Built as a button/interaction in the app |
| **NARRATE** | A Snowflake feature explanation, competitive comparison, architecture diagram, or configuration demo | Fed into demo script HTML ONLY |

**Classification rules:**

- If the step says "show a comparison between Snowflake and [competitor]" -> **NARRATE**
- If the step says "explain Time Travel" or "demonstrate Secure Sharing" -> **NARRATE**
- If the step says "display a data lineage diagram" or "architecture flow" -> **NARRATE**
- If the step says "show data/metrics/charts/KPIs" -> **APP**
- If the step says "click a button that executes/generates/calculates" -> **ACTION**
- If the step mentions role-switching or access control demonstration -> **APP** (show masked vs unmasked as a toggle, no SF labeling)
- If the step says "narrate" or "explain" or "position" -> **NARRATE**
- If the step is a "close" with quantified impact numbers -> **APP** (these are summary KPIs)

**Output format:**

```
UC1 STEP CLASSIFICATION:
Step 1: APP — Executive KPI cards (exposure, forecast error, markdown risk)
Step 2: APP — Brand-category heatmap with drill-down
Step 3: APP — Cross-brand customer signal toggle (brand-only vs unified)
Step 4: ACTION — Cortex AI recommendation (natural language inventory optimisation)
Step 5: APP — Per-brand allocation sliders with real-time P&L recalculation
Step 6: APP — Before/after/manual scenario comparison strip
Step 7: NARRATE — Sigma integration and Dataiku coexistence positioning
Step 8: APP — Backstage architecture strip (visual, not technology-labelled)

TALK TRACK ITEMS (for demo scripts):
- Step 7: "In production, this cockpit runs in Sigma — the finance team uses their existing workbooks..."
- Step 4: "The recommendation you just saw runs on Cortex AI, natively on governed EU-resident data..."
```

**Additionally, classify each step's build dependency:**

| Dependency | Description | Resolution |
|---|---|---|
| **UI-only** | Charts, KPIs, filters, text — agent builds directly | No prerequisite |
| **Data-dependent** | Requires additional seed data beyond base tables | Seed extra tables/rows in Phase 2A |
| **Object-dependent** | Requires stored procedure, view, or dynamic table | Create object in Phase 2A before page agents spawn |
| **Interactive** | Button that executes SQL (UPDATE/INSERT) and shows result | Create procedure + wire to server action |

Output as a dependency map appended to the step classification:

```
STEP DEPENDENCIES:
UC1 Step 4: Object-dependent (needs: stored procedure GENERATE_RECOMMENDATION)
UC2 Step 6: Data-dependent (needs: PEER_BENCHMARK_DATA table with comparison data)
UC3 Step 5: Interactive (needs: stored procedure APPROVE_CLAIM + UPDATE visible state)
```

**ALL object-dependent and data-dependent steps MUST be resolved in Phase 2A before page agents are spawned.** If a step cannot be built because its dependency wasn't created, the demo will have a gap.

**What page agents receive:**
- Relevant UC section from the full PRD: pass the complete UC section — do not summarise or compress
- Skill rules (SAR constraints + Visual Quality + Anti-Shortcut): ~6K tokens
- Confirmed table schemas (from Phase 2A): ~1-2K tokens

## PHASE 2: BUILD

### 2.1 Pre-Build: Scaffold the SAR Project

0. **Check and install the tools first** (quick when present; `timeout_ms: 1800000` the first time):
   ```bash
   python3 $SKILL_DIR/../pitchlab-shared/setup_check.py builder < /dev/null
   ```
   It installs Node.js (npm, npx) with Homebrew and the Snowflake CLI (in its own venv if `snow` is absent; use the path it prints in place of `snow`). If it ends with `Still needed`, show the user those lines: Homebrew needs their password, and a Snowflake CLI connection is added interactively with `! snow connection add`. Do not scaffold until it prints `READY`.

1. **Scaffold from the bundled template (do NOT run create-next-app):**
   ```bash
   $SKILL_DIR/scripts/bootstrap.sh \
     "$PWD/[company]-demo" [COMPANY] "[Company] [App Name]" "[one-line description]"
   ```
   Run it with the bash tool's `timeout_ms: 900000`. It copies `templates/sar-app/` (Next.js 15.5 pinned, Tailwind 3, shadcn config, `lib/snowflake.ts`, `lib/utils.ts`, standalone `next.config.mjs`, `app.yml` v2), substitutes the placeholders, then runs `npm install`, `shadcn add` (button card select tabs slider switch table badge separator) and a typecheck. Every step has a hard timeout and a no-output watchdog, and prints its log tail on failure. Takes about 40s. It is resumable: re-running skips completed steps.

2. **Extra dependencies (only when the PRD needs them),** always non-interactive:
   ```bash
   CI=1 npm install --no-audit --no-fund mapbox-gl react-map-gl < /dev/null
   CI=1 npx --yes shadcn@2.10.0 add -y -o dialog tooltip < /dev/null
   ```

3. **Set brand colours:** edit `--brand` / `--brand-2` in `app/globals.css` (and `--primary` / `--ring` HSL to match).

4. **`app.yml`** is already generated by the bootstrap (shown here for reference). Add `external_access_integrations` if maps are used:
   ```yaml
   version: 2

   name: [COMPANY]_DEMO
   database: [COMPANY]_DEMO_DB
   schema: APP
   query_warehouse: [COMPANY]_DEMO_WH

   label: "[Company] Demo"
   description: "[One-line description]"
   icon: public/logo.svg

   ignore:
     - node_modules
     - .next
     - .git
     - .env*

   install:
     commands:
       - [npm, ci, --include=dev]
   build:
     commands:
       - [npm, run, build]
       - [cp, -r, .next/static, .next/standalone/.next/static]
       - [cp, -r, public, .next/standalone/public]
       - [rm, -rf, node_modules]
   run:
     command: [node, .next/standalone/server.js]

   environment_variables:
     - name: SNOWFLAKE_DATABASE
       value: "[COMPANY]_DEMO_DB"
   ```

5. **No `snowflake.yml` needed.** `app.yml` version 2 handles all config including database, schema, and deploy targets. Do NOT create a `snowflake.yml` — it is legacy and causes conflicts.

6. **Download company logo:** Find logo from company website. Download to `public/logo.svg` (SVG preferred, PNG acceptable).

7. **Create Snowflake resources for the demo:**
   - Database: `[COMPANY]_DEMO_DB`
   - Schema: `APP`
   - Warehouse: `[COMPANY]_DEMO_WH` (or reuse existing)
   - No compute pool for the app (app.yml has no pool key; auto-suspend is set in app.yml). Run `setup/00_demo_clock.sql` (fill `__DEMO_DATE_ISO__` and `__TZ__`) right after creating the database: it creates DEMO_NOW() and the RESET_ALL_DEMO() stub. Check `SHOW PARAMETERS LIKE 'TIMEZONE' IN ACCOUNT` and put explicit offsets on every fixed timestamp literal. Set `DEMO_DATE` in lib/actions/ai.ts.
   Per-demo naming enables cost tracking via ACCOUNT_USAGE and clean teardown.

7b. **Mapbox EAI (if PRD uses maps):**
   ```sql
   CREATE OR REPLACE NETWORK RULE [COMPANY]_MAPBOX_RULE
     TYPE = HOST_PORT MODE = EGRESS
     VALUE_LIST = ('api.mapbox.com:443', 'tiles.mapbox.com:443', 'events.mapbox.com:443');

   CREATE OR REPLACE EXTERNAL ACCESS INTEGRATION [COMPANY]_MAPBOX_EAI
     ALLOWED_NETWORK_RULES = ([COMPANY]_MAPBOX_RULE)
     ENABLED = TRUE;

   CREATE OR REPLACE SECRET [COMPANY]_DEMO_DB.APP.MAPBOX_TOKEN
     TYPE = GENERIC_STRING
     SECRET_STRING = '<mapbox-public-token>';
   ```
   Add `external_access_integrations: [[COMPANY]_MAPBOX_EAI]` to app.yml.

8. **Model check:** Verify Cortex model availability. Try in order: `claude-sonnet-4-6`, `llama4-maverick`, `mistral-large2`. Use first that works.

### 2.2 Phase 2A — Schema and Data

1. Create tables from PRD Consolidated Data Specification
2. Load synthetic data following PRD seeding rules, volumes, and narrative assertions
3. Create stored procedures for ACTION-type interactions
4. Build SCHEMA_MANIFEST from INFORMATION_SCHEMA:

```sql
SELECT TABLE_NAME, COLUMN_NAME, DATA_TYPE
FROM INFORMATION_SCHEMA.COLUMNS
WHERE TABLE_SCHEMA = '[SCHEMA]'
ORDER BY TABLE_NAME, ORDINAL_POSITION
```

**Data Generation Rules (CRITICAL — DO NOT SKIP):**

The #1 visual flaw in generated demos is uniform/synthetic-looking data. A bar chart where all bars are the same height, or a table where every row has the same value, instantly signals "fake data" and breaks trust.

**2.2.1 Narrative Assertion Extraction**

Before writing INSERT statements, extract ALL specific values mentioned in the PRD story arcs:
- Exact figures (e.g., "£3.8M unclaimed value", "221 encounters flagged")
- Named entities (e.g., "customer_id = 'CUST-7731'", site names)
- Distributions (e.g., "~12% leakage rate", "70% resolved within 5 days")
- Hero records that the demo drills into

**2.2.2 Volume & Realism Targets**

| Table Type | Minimum Rows | Target Rows |
|---|---|---|
| Dimension tables | 20 | 50-500 |
| Fact tables | 10,000 | 50,000-150,000 |
| Transaction tables | 5,000 | 10,000-30,000 |
| Lookup/reference | 1,000 | 5,000 |

Use GENERATOR + UNIFORM/NORMAL for volume. Include seasonality, anomalies, geographic patterns.

**2.2.3 Data Realism Rules**

**Rule 1: Weighted Site/Location/Entity Distribution**

Real-world data is NEVER uniformly distributed. ALWAYS research or infer natural weighting:

```sql
-- BAD: Uniform distribution — all sites get ~33%
CASE UNIFORM(1,3,RANDOM()) WHEN 1 THEN 'Site A' WHEN 2 THEN 'Site B' ELSE 'Site C' END

-- GOOD: Weighted by realistic operational scale
CASE
  WHEN UNIFORM(1,100,RANDOM()) <= 55 THEN 'Main Warehouse'   -- largest, most activity
  WHEN UNIFORM(1,100,RANDOM()) <= 80 THEN 'Regional Hub'     -- medium
  ELSE 'Local Depot'                                          -- smallest
END
```

**Rule 2: Correlated Foreign Keys (JOIN-Safe Data)**

Fact table FK values MUST actually exist in the lookup table:

```sql
-- BAD: Independent random columns — most combinations won't match any lookup row
PRODUCT_CODE = random_from(['SKU-001','SKU-002','SKU-003']),
CATEGORY = random_from(['Fresh','Frozen','Ambient'])

-- GOOD: Select entire FK tuple from the lookup table directly
CROSS JOIN (SELECT PRODUCT_CODE, CATEGORY, UNIT_COST FROM PRODUCT_CATALOGUE) t
-- Guarantees every fact row matches a valid lookup entry with correct category
```

Use `CROSS JOIN ... QUALIFY ROW_NUMBER() OVER (ORDER BY RANDOM()) <= N` to draw N random assignments.

**Rule 3: Value Variance Within Categories**

```sql
-- BAD: Every row gets the exact same cost
TOTAL_COST = 42000

-- GOOD: Costs cluster around a base but have natural variation
TOTAL_COST = BASE_COST * (0.85 + UNIFORM(0, 30, RANDOM()) / 100.0)
-- Results in ±15% variance around the base rate
```

**Rule 4: Temporal Patterns (Not Flat)**

```sql
-- BAD: Constant daily volume, all months equal

-- GOOD: Seasonal spike, weekend drop, growth trend
CASE
  WHEN MONTH(activity_date) IN (11,12,1,2) THEN base_volume * 1.4  -- peak season
  WHEN DAYOFWEEK(activity_date) IN (6,7) THEN base_volume * 0.3    -- weekend drop
  ELSE base_volume
END
```

**Rule 5: Status Distributions Should Tell a Story**

```sql
-- BAD: Equal distribution across all statuses
STATUS = CASE UNIFORM(1,4,RANDOM()) WHEN 1 THEN 'Resolved' ...

-- GOOD: Narrative-driven distribution
CASE
  WHEN UNIFORM(1,100,RANDOM()) <= 60 THEN 'Resolved'       -- most are done
  WHEN UNIFORM(1,100,RANDOM()) <= 85 THEN 'In Progress'    -- some in flight
  WHEN UNIFORM(1,100,RANDOM()) <= 95 THEN 'Escalated'      -- few stuck
  ELSE 'Overdue'                                             -- rare but visible
END
```

**Rule 6: Hero Records Must Stand Out**

The hero record(s) used for drill-through MUST have distinctive values — the highest tariff, the longest delay, the most complex pathway. They should be immediately visible at the top of sorted tables, not buried in uniform rows.

**Validation Checklist (run after data generation):**
```sql
-- Check: No category has >80% of rows unless intentionally dominant
SELECT category_col, COUNT(*), ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 1) AS pct
FROM fact_table GROUP BY 1 ORDER BY 2 DESC;

-- Check: Lookup JOINs return variety
SELECT lookup.display_col, COUNT(*) FROM fact JOIN lookup ON ... GROUP BY 1;
-- Should show multiple distinct values, not one repeated row.

-- Check: Numeric columns have meaningful spread
SELECT MIN(val), AVG(val), MAX(val), STDDEV(val) FROM fact_table;
-- STDDEV should be >10% of AVG for most business metrics.
```

- Locale-appropriate formatting (dates, currency, postcodes matching the customer's region)
- Seeded names, addresses, product names, free-text notes and status labels in the demo language (3.10); IDs and codes stay ASCII

### 2.3 Phase 2B — Snowflake Connection Helper

`lib/snowflake.ts` is provided by the template (`server-only`, SPCS OAuth token). Reference version:

```typescript
import snowflake from "snowflake-sdk"
import fs from "fs"

const SPCS_TOKEN_PATH = "/snowflake/session/token"

function getConnection() {
  const token = fs.readFileSync(SPCS_TOKEN_PATH, "utf8").trim()
  return snowflake.createConnection({
    accessUrl: `https://${process.env.SNOWFLAKE_HOST}`,
    authenticator: "OAUTH",
    token,
    database: process.env.SNOWFLAKE_DATABASE,
    schema: "APP",
    warehouse: process.env.SNOWFLAKE_WAREHOUSE ?? "DEMO_WH",
  })
}

export async function querySnowflake(
  sql: string,
  binds: (string | number)[] = []
): Promise<Record<string, unknown>[]> {
  return new Promise((resolve, reject) => {
    const conn = getConnection()
    conn.connect((err) => {
      if (err) return reject(err)
      conn.execute({
        sqlText: sql,
        binds,
        complete: (err, _stmt, rows) => {
          conn.destroy(() => {})
          if (err) return reject(err)
          resolve(rows as Record<string, unknown>[])
        },
      })
    })
  })
}
```

For local development (no SPCS token), fall back to `~/.snowflake/config.toml` credentials.

### 2.4 Phase 2C — Page Generation (React Dashboards)

**MANDATORY: Generate pages using parallel background agents.**

Each agent receives:
- The SCHEMA_MANIFEST
- The UC's APP-classified steps (not the full PRD)
- The ACTION-classified steps
- The persona description
- The Page Design Rules (Section 3 below)
- The SAR Compatibility Rules (Section 4 below)

**Each agent does NOT receive:**
- NARRATE-classified steps (those go to demo script agents)
- Competitive positioning content
- Technology explanation content
- The words "Snowflake", "Horizon", "Cortex", "Time Travel"

**MANDATORY AGENT PROMPT FORMAT:**

```
BUILD A FUNCTIONAL DASHBOARD PAGE as a Next.js 15 App Router page.

PERSONA: [Role — e.g., "CFO / Finance Director"]
PURPOSE: [What this person uses it for daily — e.g., "Monitor inventory exposure, review forecast accuracy, approve reallocation decisions"]
ROUTE: /[slug] (create app/[slug]/page.tsx)

LAYOUT:
[Banner + Logo] -> [Filter Row] -> [KPI Row] -> [Primary Chart] -> [Secondary Section] -> [Action Buttons]

FEATURES TO BUILD:
- [APP Step 1: description]
- [APP Step 2: description]
- [APP Step 3: description]
- [ACTION Step: description — wire to server action calling stored procedure or generateInsight (AI_COMPLETE)]

DATA TO SHOW:
- [KPI 1: metric name, source table/column]
- [KPI 2: metric name, source table/column]
- [Chart: type (area/bar/line/heatmap), dimensions, measures]
- [Table: entity list with key columns]

SCHEMA_MANIFEST:
[compact table/column listing]

TECH STACK:
- Framework: Next.js 15 App Router, React 19, TypeScript
- Styling: Tailwind CSS + shadcn/ui (Card, Select, Button, Tabs, Slider, Table, Badge)
- Charts: Recharts (AreaChart, BarChart, LineChart, PieChart, ComposedChart)
- Data: Server actions in lib/actions/ using querySnowflake() helper
- AI: generateInsight() from lib/actions/ai.ts (AI_COMPLETE, markdown stripped, figures limited to DATA)

RULES:
[SAR Compatibility Rules + Page Design Rules from Sections 3 and 4]
[Anti-Shortcut Rules S1-S6 from Section 2.5.1]

MANDATORY CHECKLIST — mark each as you build:
[ ] Every PRD [SCREEN] step has a corresponding UI element
[ ] Every PRD [ACTION] step has a working Button -> server action -> visible result
[ ] At least one Recharts chart as primary visual (not just cards/tables)
[ ] At least 2 different viz tiers from Section 5.1 used on this page
[ ] KPI cards use large numbers with brand accent colour
[ ] All data fetched via server actions (no hardcoded values — S1)
[ ] JSON/VARIANT columns parsed and rendered as structured UI (S2)
[ ] Every stored procedure in schema wired to a button (S3)
[ ] Before/after comparisons show BOTH states (S4)
[ ] All quantified metrics from PRD appear as KpiCards or highlighted values (S6)
[ ] No Snowflake/Cortex branding in any visible JSX
[ ] AI responses render in styled Cards, not raw text dumps
[ ] Tables use shadcn Table with dark styling, max 2 per page
[ ] No ASCII art or monospace diagrams — use Tailwind-styled components

After writing the file, output your checklist with [x] for implemented, [N/A] for items
that don't apply to this UC (e.g. no JSON columns, no before/after comparison),
and "BLOCKED: ..." for any item you could not complete. Do not force-fit features
just to tick a box — mark N/A and move on.
```

### 2.5 Phase 2D — Validation

#### 2.5.1 Anti-Shortcut Rules (INCLUDE IN EVERY PAGE AGENT PROMPT)

These rules address exact failure modes observed in production. Violations mean the page is rejected:

```
S1. "QUERY, DON'T HARDCODE"
    If data exists in the database, query it via a server action. NEVER build JSX with
    hardcoded values when you could SELECT those same values from Snowflake. Hardcoding
    creates drift between data and display and signals "fake" to the audience.
    Exception: Architecture diagrams and conceptual flow charts (no table behind them).

S2. "EXPAND JSON COLUMNS"
    VARIANT/JSON columns (e.g., extracted_signals, ai_analysis_json) are almost always
    the key insight. You MUST: (1) query the column, (2) parse it in the server action,
    (3) render the contents as structured UI (Cards, lists, formatted text).
    Omitting JSON columns because they are "complex" hides the WOW moment.

S3. "WIRE PROCEDURES TO BUTTONS"
    Every stored procedure in the schema must be callable from the UI. If the PRD says
    "execute PROCEDURE_NAME", create a Button -> server action -> CALL procedure -> display
    result. Describing what a procedure does without calling it is documentation, not a demo.

S4. "SHOW BOTH STATES"
    Before/after comparisons, state transitions (e.g., "96%→97.4%", "access revoked→granted")
    MUST show BOTH sides. Use either:
    - Side-by-side layout (left = before, right = after)
    - A button that triggers the transition and re-fetches to show the new state
    Showing only the "after" state makes the narrative invisible.

S5. "ROLE-SWITCH MUST BE SIMULATED LIVE"
    SAR apps run as a single service role — you cannot switch Snowflake roles mid-session.
    Instead, simulate access control with contrasting queries:
    - Query 1: Full results (admin view — no WHERE filter)
    - Query 2: Filtered by jurisdiction/role (restricted view — WHERE region = X)
    Show both results side-by-side via a toggle or Select component. The SE narrates
    that this is powered by Dynamic Data Masking or Row Access Policies underneath.
    Do NOT just describe what a different role would see.

S6. "QUANTIFIED METRICS FROM PRD ARE MANDATORY"
    If the PRD specifies a metric with a specific value (e.g., "detected in 23 seconds",
    "£2.1M savings"), that metric MUST appear prominently in the UI — as a KpiCard,
    highlighted table cell, or annotated chart. Calculate from data where possible.
    Do NOT omit quantified claims — they are the evidence that makes the demo credible.
```

#### 2.5.2 Grep Validation Checks

After all agents complete:

```bash
# Ban: Any Snowflake branding in visible UI
grep -rn "Snowflake\|Cortex\|Horizon\|Time Travel\|Dynamic Table\|Secure Share\|Zero.Copy" app/ --include="*.tsx" | grep -v "^\s*//" | grep -v "server action"
# EVERY match must be inside a comment or server-side code — never in JSX output

# Ban: Generic AI chatbot pattern
grep -rn "Ask.*AI\|Ask Cortex\|Ask Snowflake" app/ --include="*.tsx"
# Must return zero results

# Ban: Progressive disclosure step buttons
grep -rn "next_step\|currentStep\|step.*===.*[0-9]" app/ --include="*.tsx"
# Must return zero results (no step-state tracking)

# Ban: Technology panels
grep -rn "Data Lineage\|Architecture.*Flow\|Competitive\|vs Databricks\|vs Fabric" app/ --include="*.tsx"
# Must return zero results in JSX output

# Verify: Charts present on every page
grep -rl "recharts\|Recharts\|AreaChart\|BarChart\|LineChart" app/ --include="*.tsx"
# Every UC page must appear

# Verify: shadcn components used
grep -rl "from.*@/components/ui" app/ --include="*.tsx"
# Every page must use shadcn components

# Verify: Server actions for data
grep -rl "use server" lib/ --include="*.ts"
# Must have server action files

# Verify: Column references match schema
grep -rn "SELECT\|FROM\|WHERE\|JOIN" lib/actions/ --include="*.ts"
# Cross-check every column name against SCHEMA_MANIFEST — mismatches cause runtime errors

# Verify: No inline SQL interpolation (injection risk)
grep -rn '\$\{.*\}' lib/actions/ --include="*.ts" | grep -i "select\|insert\|update\|delete"
# Must return zero — use parameterised binds, not template literals
```

#### 2.5.3 Per-UC WOW Validation (MANDATORY)

For EACH UC page, verify its specific WOW feature is implemented. If ANY check fails, the page must be fixed before deployment:

```bash
# Every page MUST have an interactive action (button or form that triggers a server action)
grep -rl "onClick\|onSubmit\|action=" app/ --include="*.tsx"
# Each UC page file MUST appear. If absent → page is passive, not WOW.

# Every page MUST have a data-driven chart (not just cards and tables)
grep -rl "AreaChart\|BarChart\|LineChart\|PieChart\|HeatMap\|ScatterChart" app/ --include="*.tsx"
# Each UC page file MUST appear.

# UC-specific WOW checks (adapt to match PRD):
# - UCs with CRUD: grep for form submission + INSERT/UPDATE server actions
# - UCs with AI: grep for generateInsight / AI_COMPLETE in server actions
# - UCs with maps: grep for mapbox-gl or Map component
# - UCs with forecasting: grep for FORECAST or confidence band rendering
# - UCs with anomaly detection: grep for ANOMALY_DETECTION or threshold highlighting
```

If WOW checks fail: do NOT deploy. Fix the specific page by adding the missing feature.

#### 2.5.4 Story Arc Coverage Matrix (Post-Build Quality Gate)

After deployment and page-load verification, perform a final quality gate:

1. Read each generated page file (.tsx)
2. For each PRD story arc step, verify it has a corresponding UI element in the page
3. Output a coverage matrix:

```
STORY ARC COVERAGE:
UC1: 8/10 steps implemented | GAPS: Step 7 (closed loop action), Step 10 (summary)
UC2: 7/9 steps implemented | GAPS: Step 8 (data sharing demo)
...
```

4. If any UC has <100% coverage on WOW moments or <90% on all steps, iterate:
   - Identify the specific missing elements
   - Generate a targeted fix
   - Re-deploy and re-verify

**Classification criteria (be strict):**
- **IMPLEMENTED** = Live query executes via server action, results render, UI matches PRD description
- **PARTIALLY IMPLEMENTED** = Element exists but is static, hardcoded, or missing sub-components
- **MISSING** = No corresponding UI element at all

PARTIALLY IMPLEMENTED on a WOW step is NOT acceptable. WOW steps must be fully IMPLEMENTED.

### 2.6 Phase 2E — Deployment

```bash
# Build locally first to catch errors (timeout_ms 600000)
CI=1 npm run build < /dev/null > .build-logs/build.log 2>&1; tail -20 .build-logs/build.log

# Deploy to Snowflake (timeout_ms 900000) - log to file, then read the result
rm -f .build-logs/deploy.log; snow app deploy --connection [connection-name] < /dev/null > .build-logs/deploy.log 2>&1; tail -20 .build-logs/deploy.log

# Verify
snow app status --connection [connection-name] < /dev/null
```

Confirm the app is "ready" and accessible at the SPCS URL.

---

## SECTION 3: PAGE DESIGN RULES

### 3.1 Dashboard Layout (MANDATORY for every page)

Every page follows this structure as a Next.js page component:

```typescript
// app/[route]/page.tsx — Server component for data fetching
import { querySnowflake } from "@/lib/snowflake"
import { DashboardClient } from "./client"

export default async function Page() {
  // Fetch all data server-side
  const [kpis, chartData, tableData] = await Promise.all([
    querySnowflake("SELECT ... FROM ..."),
    querySnowflake("SELECT ... FROM ... ORDER BY ..."),
    querySnowflake("SELECT ... FROM ... LIMIT 100"),
  ])
  return <DashboardClient kpis={kpis} chartData={chartData} tableData={tableData} />
}
```

```typescript
// app/[route]/client.tsx — Client component for interactivity
"use client"
import { Card } from "@/components/ui/card"
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { AreaChart, Area, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from "recharts"

// 1. Branded banner (customer logo, dashboard title, no Snowflake text)
// 2. Filter row (entity selector, date range, category)
// 3. KPI row (3-4 headline metrics as styled Cards)
// 4. Primary visualization (Recharts chart — largest visual on the page)
// 5. Secondary section (drill-through table, comparison, or detail view)
// 6. Action section (1-2 contextual AI/procedure buttons)
```

### 3.2 No Technology Panels

The following elements MUST NOT appear anywhere in the visible page:
- Data lineage diagrams
- Architecture flow diagrams
- Competitive comparison tables (Snowflake vs X)
- Secure Data Sharing panels with "ZERO-COPY" labels
- Feature explanation cards ("Time Travel allows...")
- Any text containing "Snowflake", "Cortex", "Horizon", "Snowpark", "Snowpipe"

If the PRD story arc describes these, they go in the **demo script talk track ONLY**.

### 3.3 Zero Snowflake Branding

| Element | Allowed | Not Allowed |
|---|---|---|
| Page titles | "Margin Control Room" | "Snowflake Margin Dashboard" |
| AI button labels | "Recommend Reallocation" | "Ask Cortex AI" |
| Refresh timestamps | "Last refreshed: 07:42 today" | "Snowpipe last run: 07:42" |
| Masking demo | Toggle labelled "Full Access / Restricted View" | "Horizon Dynamic Data Masking" |
| Date comparison | "Compare Periods" date selector | "Time Travel Query" |
| Footer | Company name only | "Powered by Snowflake" |

### 3.4 AI Button Design

Every page has 1-2 buttons that call generateInsight() (template lib/actions/ai.ts, AI_COMPLETE) via a server action. The button:
- Is labelled with the BUSINESS ACTION it performs (never "AI" or "Cortex")
- Takes CONTEXT from the currently filtered/selected data on the page
- Produces OUTPUT formatted as a styled Card, not raw text
- Uses React `useTransition` for a loading state with a business label

**Server action pattern:**
```typescript
// lib/actions/ai.ts
"use server"
import { querySnowflake } from "@/lib/snowflake"

const AI_MODEL = "claude-sonnet-4-6"

export async function getRecommendation(context: string): Promise<string> {
  const prompt = `Based on this data:\n${context}\n\nProvide a specific recommendation...`
  const rows = await querySnowflake(
    `SELECT AI_COMPLETE(model => ?, prompt => ?) AS RESPONSE`,
    [AI_MODEL, prompt]
  )
  return String(rows[0]?.RESPONSE ?? "")
}
```

**Client usage pattern:**
```typescript
"use client"
import { useState, useTransition } from "react"
import { getRecommendation } from "@/lib/actions/ai"
import { Button } from "@/components/ui/button"
import { Card } from "@/components/ui/card"

function RecommendationPanel({ context }: { context: string }) {
  const [result, setResult] = useState<string | null>(null)
  const [isPending, startTransition] = useTransition()

  return (
    <>
      <Button
        onClick={() => startTransition(async () => {
          const r = await getRecommendation(context)
          setResult(r)
        })}
        disabled={isPending}
      >
        {isPending ? "Generating recommendation..." : "Recommend Optimal Reallocation"}
      </Button>
      {result && (
        <Card className="mt-4 p-6 bg-[#0f1d2e] border-[var(--brand)]">
          <div className="text-xs font-semibold uppercase tracking-wider text-[var(--brand)] mb-2">RECOMMENDATION</div>
          <div className="text-sm text-[#a0c0d8] whitespace-pre-wrap">{result}</div>
        </Card>
      )}
    </>
  )
}
```

### 3.5 Filters Drive Everything

Client-side state controls which data is displayed. When the user changes a filter, the relevant section re-renders:

```typescript
const [selectedBrand, setSelectedBrand] = useState("all")
const [period, setPeriod] = useState("30d")

// Filter data client-side (data was fetched server-side in parent)
const filtered = chartData.filter(d =>
  (selectedBrand === "all" || d.BRAND === selectedBrand) &&
  withinPeriod(d.DATE, period)
)
```

For large datasets, use server actions to re-query:
```typescript
const [data, setData] = useState(initialData)
const [isPending, startTransition] = useTransition()

function onFilterChange(brand: string) {
  setSelectedBrand(brand)
  startTransition(async () => {
    const rows = await fetchByBrand(brand) // server action
    setData(rows)
  })
}
```

### 3.6 Role/Access Toggle (replaces "RBAC Demo")

Implement as a Switch or RadioGroup:

```typescript
<div className="flex items-center gap-3">
  <span className="text-sm text-[#8aafc7]">Full Access</span>
  <Switch checked={restricted} onCheckedChange={setRestricted} />
  <span className="text-sm text-[#8aafc7]">Restricted View</span>
</div>
```

The data query changes based on toggle state (full names vs "***REDACTED***"). The presenter narrates: "Notice when I switch to Restricted View, customer names are masked. This is dynamic masking enforced at the platform level."

### 3.7 Interactive Sliders for Scenario Modelling

For what-if scenarios (e.g., inventory reallocation), use shadcn Slider:

```typescript
import { Slider } from "@/components/ui/slider"

function AllocationSlider({ brand, current, onChange }: Props) {
  return (
    <div className="flex items-center gap-4">
      <span className="text-sm text-[#8aafc7] w-32">{brand}</span>
      <Slider
        value={[current]}
        min={0} max={10000} step={100}
        onValueChange={([v]) => onChange(v)}
        className="flex-1"
      />
      <span className="text-sm font-mono text-white w-20 text-right">{current.toLocaleString()}</span>
    </div>
  )
}
```

Slider changes recalculate P&L impact client-side in real time. Show before/after in a comparison strip.

### 3.8 KPI Cards Pattern

```typescript
function KpiCard({ label, value, subvalue, accent }: Props) {
  return (
    <Card className="p-5 bg-[rgba(255,255,255,0.02)] border-[rgba(255,255,255,0.06)]">
      <div className="text-[10px] font-semibold uppercase tracking-wider text-[#5a7a8a] mb-2">{label}</div>
      <div className={`text-3xl font-extrabold ${accent ? `text-[${accent}]` : "text-white"}`}>{value}</div>
      {subvalue && <div className="text-xs text-[#5a7a8a] mt-1">{subvalue}</div>}
    </Card>
  )
}
```

### 3.9 Chart Theme (Recharts)

All Recharts charts use a consistent dark theme:

```typescript
const CHART_COLORS = ["#29b5e8", "#ff9800", "#4caf50", "#e91e63", "#9c27b0", "#00bcd4"]

// Standard chart wrapper
<ResponsiveContainer width="100%" height={350}>
  <AreaChart data={data}>
    <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.06)" />
    <XAxis dataKey="date" stroke="#5a7a8a" tick={{ fill: "#8aafc7", fontSize: 11 }} />
    <YAxis stroke="#5a7a8a" tick={{ fill: "#8aafc7", fontSize: 11 }} />
    <Tooltip
      contentStyle={{ background: "#0f1d2e", border: "1px solid rgba(255,255,255,0.1)", borderRadius: 8 }}
      labelStyle={{ color: "#a0c0d8" }}
    />
    <Area type="monotone" dataKey="value" stroke="#29b5e8" fill="rgba(41,181,232,0.15)" />
  </AreaChart>
</ResponsiveContainer>
```

---

### 3.10 Demo Language and Right-to-Left (MANDATORY when the demo language is not English)

The demo is built in the PRD's demo language (1.1 item 12). Pass the language, its code and the direction to every page agent and every script agent.

- **In the language:** every on-screen string (navigation, page titles, labels, buttons, placeholders, table headers, empty states, toasts, alerts, chart titles, axis labels, legends, tooltips), seeded names, addresses and free text, AI prompt instructions ("Respond in <language>"), AI outputs, and the three demo scripts.
- **Stays English:** code, file names, routes, SQL, table and column names, enum values stored in the database (map them to display labels), and Snowflake feature names in the scripts.
- **Strings:** keep UI text in one `lib/i18n.ts` dictionary rather than scattered literals, so a wording fix is a single edit. Do not add an i18n framework.
- **Formatting:** `<html lang="<code>">`; dates with the matching `date-fns/locale`; numbers and currency with `Intl.NumberFormat("<code>-<REGION>", ...)`. Use Western digits unless the PRD says otherwise.
- **Right-to-left (Arabic, Hebrew):**
  - `<html lang="<code>" dir="rtl">`; the sidebar and navigation sit on the right.
  - Use Tailwind logical classes (`ms-`/`me-`/`ps-`/`pe-`, `start-`/`end-`, `text-start`) instead of `ml-`/`mr-`/`pl-`/`pr-`/`left-`/`right-`/`text-left`.
  - Mirror direction-meaning icons (chevrons, back/next arrows) with `rtl:rotate-180`; leave logos, charts and media controls unmirrored.
  - Keep charts, maps, code, SQL, IDs, phone numbers and figures left-to-right: wrap Recharts and Mapbox containers in `dir="ltr"`, and wrap inline IDs or English product names in `<bdi>`.
  - Fonts: system stack plus a font with Hebrew/Arabic glyphs (e.g. Noto Sans Hebrew / Noto Sans Arabic via next/font).
- **Validation (2.5):**
  - Grep the built `.tsx` for English UI literals outside `lib/i18n.ts`; there should be none.
  - Load each page and check that no English labels remain and that AI responses come back in the language.
  - For RTL, also check that the layout is mirrored and the charts read left-to-right.

## SECTION 4: SAR COMPATIBILITY RULES

```
MANDATORY RULES:
1. Framework: Next.js 15 App Router, React 19, TypeScript. NO pages/ directory.
2. Styling: Tailwind CSS + shadcn/ui. NO CSS modules, NO styled-components.
3. Output: next.config.mjs MUST set output: "standalone" for SPCS deployment.
4. Data fetching: Server actions in lib/actions/ using querySnowflake() helper. NO API routes for data.
5. Snowflake connection: SPCS token auth via /snowflake/session/token. Service-rights by default.
6. Column names from Snowflake are UPPERCASE — always reference as row.COLUMN_NAME.
7. AI model: AI_COMPLETE(model => ?, prompt => ?, model_parameters => {...}) via the template server action lib/actions/ai.ts (generateInsight). NOT SNOWFLAKE.CORTEX.COMPLETE (the SQL tool rejects it). Model name in server config only, NEVER in client code or UI.
8. Deployment: snow app deploy with app.yml (no snowflake.yml needed).
9. app.yml phases: install (npm ci), build (npm run build + copy static/public), run (node .next/standalone/server.js).
10. environment_variables in app.yml: SNOWFLAKE_DATABASE for the demo database.
11. Images/assets: public/ directory. Copied during build phase. Reference as /filename.ext.
12. NO window/document in server components. Use "use client" directive for interactive components.
13. Charts (Recharts, Nivo) are client components only — they need DOM. Fetch data in parent server component, pass as props.
14. Forms and mutations: React useActionState or useTransition + server actions. NO API routes.
15. Long-running Cortex calls: use querySnowflakeLongRunning (async submit + poll) or embedded SQL UPDATE pattern.
16. Logo: download to public/logo.svg. Reference as /logo.svg in next/image or img tag.
17. NO "use server" directive in component files. Server actions live in lib/actions/.
18. Parallel data fetching: use Promise.all() in server components for independent queries.
19. Error handling: error.tsx boundary per route segment.
20. Loading states: loading.tsx per route for Suspense boundaries.
21. Dark theme: background #0a1628, text #a0c0d8, muted #5a7a8a, accent from customer brand.
22. Tailwind config: extend theme with customer brand colour as CSS variable --brand.
23. ALL table references in SQL: fully-qualified paths (DB.SCHEMA.TABLE).
24. Widget keys: all list-rendered interactive elements need unique key props.
25. NO inline SQL string interpolation with user input — use parameterised binds.
26. Reserved env var names: PORT, HOSTNAME, NODE_ENV, SF_SNOWFS_*, SNOWFLAKE_AUTH_MODE, SNOWFLAKE_INSECURE_MODE, NEXT_PRIVATE_STANDALONE — NEVER use these in app.yml environment_variables.
27. No $$ in any app.yml string value (label, description, env value). Deploy parser treats it as a delimiter and deploy fails.
28. No runtime network egress without an External Access Integration (EAI). Build-time egress is npm + Google Fonts only; custom build-time hosts need build_eai.
29. execute_as_role is set-once. Cannot change after first deploy without dropping and recreating the app.
30. install, build, run blocks MUST be top-level in app.yml. Nesting under targets silently ignores them.
31. app.yml MUST include version: 2 at the top level. Without it the entire file is ignored.
32. Apps in a personal database (USER$) cannot be shared. Always deploy to a dedicated database ([COMPANY]_DEMO_DB).
33. auto_suspend_secs minimum is 300 (app.yml defaults to 0 = never suspend; the template sets 300). max_instances cap is 10. No UNDROP APPLICATION SERVICE. No CREATE OR REPLACE — use CREATE OR ALTER.
34. Compute: app.yml has NO compute-pool key — Snowflake App Runtime chooses the compute. Do not create a [COMPANY]_DEMO_POOL for the app (it sits unused). Attribute cost via the app service and the dedicated [COMPANY]_DEMO_WH query warehouse.
35. Stage: do NOT set code_stage in app.yml — the CLI auto-creates upload storage. Setting code_stage on a personal database target fails the deploy.
36. Only create a compute pool if the demo runs its own SPCS service (not the app). If you do, it MUST set AUTO_SUSPEND_SECS = 300 and AUTO_RESUME = TRUE.
37. Hero records: during data seeding, create 3-5 named standout records per UC with exaggerated signals (high risk, high value, clear story). Document the exact record names and the demo path to reach them (e.g. "Open Thornfield & Co → see churn risk spike → click Recommend Action"). The presenter must know which records to navigate to without hunting.
38. Approved extra dependencies beyond the base stack: TanStack Table (sortable/filterable grids), React Hook Form + Zod (CRUD form validation), date-fns (date handling in the demo locale, e.g. `date-fns/locale` `he`, `de`, `enGB`), mapbox-gl (map visualizations). Add these to the npm install step when the PRD requires them. Do NOT add unlisted dependencies without checking compatibility.
39. No PDF export libraries (@react-pdf/renderer, jsPDF, pdfmake). Demo wow comes from the live app, not downloaded files. If the PRD specifies PDF export, stub the button with a toast ("Report scheduled — available in your inbox") or use window.print() with @media print CSS as a lightweight fallback.
40. Maps: when a UC has a geographic dimension (logistics, depots, routes, regional heatmaps), use Mapbox GL JS for WOW-factor map visualizations. The scaffold step MUST create a Snowflake network rule and External Access Integration (EAI) for Mapbox: ALLOWED hosts are api.mapbox.com, tiles.mapbox.com, events.mapbox.com (all port 443). Store the Mapbox token as a Snowflake secret (not an env var). Add external_access_integrations to app.yml. Mapbox free tier (50K loads/month) is sufficient for demos.
41. Timezones: the account TIMEZONE (often America/Los_Angeles) is applied to offset-less timestamp literals. Every fixed literal in seed data, views and procedures carries an explicit offset ('2026-11-02 10:14:00 +00:00'). Verify hero KPIs from a session using the account default timezone, not only from the data agent's session.
42. Demo clock: every procedure that stamps a time uses DEMO_NOW() (setup/00_demo_clock.sql), never CURRENT_TIMESTAMP(). Functions are not allowed inside INSERT ... VALUES, so assign first: LET v_now TIMESTAMP_TZ := DB.APP.DEMO_NOW(); then VALUES (..., :v_now). Client components never show `new Date()` as a record time; use the DB value or demoNowIso().
43. Reset: every UC gets RESET_UCn_DEMO(); add each to RESET_ALL_DEMO(). Run the WOW procedures end-to-end in SQL (scripts/wow_test.sql per demo) and then RESET_ALL_DEMO() before declaring the build done.
44. Data agents: split SQL into files of at most ~250 lines (agents hit output-token limits on bigger writes); bulk rows via GENERATOR, not literal VALUES lists. Write a file and run it in separate steps, never in the same parallel tool block.
45. Lookup keys: when a server action filters one table by a value from another (e.g. component family), check the two value sets actually match (SELECT DISTINCT both); prefer shared keys such as device category or IDs.
46. Browser verification: Radix tabs switch on mousedown. In browser_run_code use el.dispatchEvent(new MouseEvent('mousedown', {bubbles: true, cancelable: true, button: 0, view: window})); plain .click() works for buttons. Run a page script only after browser_navigate has returned (separate call).
47. AI text quality: generateInsight strips markdown and forbids figures not in DATA; still read one AI output per page during verification for invented numbers or time spans.
```

---

## SECTION 5: VISUAL QUALITY RULES

```
V1. CHARTS OVER TABLES.
    Every page MUST lead with at least one Recharts chart as the primary visual.
    Tables are supporting detail (use shadcn Table with dark styling, max 2 per page).

V2. KPI CARDS FOR HEADLINES.
    Headline metrics render as styled Cards (large number, small label, brand colour accent).
    Use the KpiCard pattern from Section 3.8.

V3. VISUALIZATION VARIETY.
    Across the full demo, include minimum:
    - 1 heatmap (Nivo HeatMap or Recharts cells)
    - 1 multi-line time-series (Recharts LineChart)
    - 1 area chart showing volume/magnitude (Recharts AreaChart)
    - 2+ pages with 2+ charts each
    - If data has geographic dimension: consider a map visualization

V4. NO ASCII ART OR MONOSPACE DIAGRAMS.
    Any visual that isn't a chart or table must be styled with Tailwind (flexbox, grid, Cards, Badges).

V5. CONTEXTUAL AI OUTPUT.
    AI responses render as styled Cards (dark background, brand-coloured header, formatted text).
    Never raw text dumps. Use whitespace-pre-wrap for multi-paragraph responses.

V5b. AI PROVENANCE.
    After any button that triggers AI, show:
    1. The AI response in a styled Card (V5)
    2. A collapsible section "How this was generated" showing what data was analysed
    User-facing text must say "Cortex AI" — NEVER expose the model identifier
    (e.g., llama4-maverick, claude-sonnet) to the audience. Keep AI_MODEL in
    server-side code only; all visible labels, badges, and spinners say "Cortex AI".

V6. DARK TABLE STYLING.
    Use shadcn Table with Tailwind dark classes:
    - Header: bg-[rgba(255,255,255,0.02)] text-[#5a7a8a] text-[10px] uppercase tracking-wider
    - Cells: text-[#a0c0d8] border-b border-[rgba(255,255,255,0.04)]
    - Hover: hover:bg-[rgba(255,255,255,0.02)]

V7. BEFORE/AFTER CHARTS MUST SHOW BOTH STATES.
    Time-series with a "degradation" or "improvement" story must include data points
    on both sides of the event. A flat line with a dramatic title is confusing.

V8. ANIMATED TRANSITIONS FOR KEY MOMENTS.
    Use CSS transitions (Tailwind transition-all) for:
    - KPI card value changes when filters update
    - Scenario comparison when AI recommendation applies
    - Toggle reveal moments (brand-only vs cross-brand)
```

### 5.1 Visualisation Selection Hierarchy

Before rendering any data element, consult this hierarchy. Use the HIGHEST-impact visualization that fits the data shape AND the narrative context of the page. Never default to a table when a higher-tier option tells the story better. Every page must use at least 2 different tiers.

The hierarchy is a tool for storytelling, not decoration. Each visualization must advance the page's narrative arc -- if a chart doesn't support the "so what?" of the use case, don't include it just because the data fits.

```
TIER  DATA SHAPE                           VISUALIZATION                          NOTES
───────────────────────────────────────────────────────────────────────────────────────────────────
 1    Geographic / location / routes        Mapbox GL JS (markers, routes, hex)    Highest WOW. H3 hexagons for density. Animate routes.
 2    Spatial layout / floorplan / network  Custom SVG overlay or Mapbox indoor    Warehouse layouts, factory floors, network topology.
 3    Process / flow / pathway              React Flow or custom Sankey SVG        Proportional widths show volume. Highlight fault nodes.
 4    Video / image analysis result         Side-by-side: source media + AI card   Cortex Vision output overlaid on frames. Timeline scrubber.
 5    Time-series / trend / forecast        Recharts LineChart / AreaChart         Annotate events/drops. Forecast confidence band. Both states (V7).
 6    Anomaly / threshold breach            Recharts ComposedChart + ReferenceLine Highlight anomalous points with colour. Show threshold bands.
 7    Single KPI vs target                  Radial gauge (custom SVG) or KpiCard   Arc with gap-to-target. Green/amber/red by threshold.
 8    Categorical comparison (<=8 cats)     Recharts BarChart (vertical)           Sort by value. Brand accent for top category.
 9    Categorical comparison (>8 cats)      Recharts BarChart (horizontal)         Horizontal gives label space. Sort descending.
10    Rankings changing over time           Recharts LineChart as bump chart        Thick lines, rank on y-axis (inverted: 1 at top).
11    Financial build-up / breakdown        Custom waterfall (Recharts BarChart)    Stacked offsets. Green positive, red negative.
12    Part-to-whole / composition           Recharts PieChart or Treemap           Pie for <=6 segments. Treemap for hierarchical breakdowns.
13    Correlation / clustering              Recharts ScatterChart                  AI-classified segments with colour coding.
14    Multi-entity status over time         Nivo HeatMap                           Min 35px/row. Full x/y coverage. Colour scale with legend.
15    Before/after or period comparison     Paired bars or slope chart              Side-by-side comparison. Label the delta.
16    Document / text AI output             Structured card with parsed sections    AI_EXTRACT / AI_PARSE results in styled cards, not raw JSON.
17    Conversational AI / agent output      Chat interface with tool-use cards      Cortex Agent responses with source attribution and tool traces.
18    Tabular detail (supporting only)      shadcn Table with dark styling          NEVER as primary viz. Supporting context after a chart.
```

**Selection rules:**
- A visualization earns its place by answering a question the audience would ask. If you can't articulate what question it answers, remove it.
- Pair high-impact charts (tiers 1-7) with brief narrative text above explaining what to look for.
- Tables (tier 18) are for drill-down detail AFTER a chart has told the headline story.
- When data fits multiple tiers, choose the one that best serves the page's story arc.
- Maximum 3-4 visualizations per page. Beyond that, the page loses focus.
- Every page must use at least 2 different tiers.
- At least one UC per demo MUST use a Tier 1-4 WOW visualisation if the data supports it.

---

### 5.2 Snowflake WOW Pattern Library

These are capability-driven demo patterns that go beyond dashboards and CRUD. Each pattern leverages Snowflake features (GA or Public Preview) to create differentiated experiences that other vendors cannot easily replicate. When the PRD specifies a WOW pattern tag (e.g. "Pattern B"), use the corresponding pattern below.

**Pattern A: Vision and Media Analysis** (Cortex AI_COMPLETE with images/video)
- Analyse camera frames, product photos, shelf images, or scanned documents using AI_COMPLETE with image inputs
- UI: side-by-side layout — source image/frame on left, structured AI extraction card on right
- For video: timeline scrubber showing AI analysis results per frame or interval
- For batch: grid of thumbnails with classification badges, click to expand
- Examples: cold chain compliance (QR scan on crates + temperature timeline), retail shelf compliance (planogram vs actual), construction site safety (PPE detection), quality inspection (defect classification on production line photos)
- Snowflake features: AI_COMPLETE (multimodal), AI_CLASSIFY (images), stages for media storage

**Pattern B: Spatial Route and Floorplan Tracking**
- Plot entity movement on a map or indoor floorplan with timestamps and dwell-time analysis
- UI: Mapbox map (outdoor) or custom SVG overlay (indoor) with animated path replay, colour-coded by status/risk
- Timeline control: scrub through time to see position at any moment, with KPI cards updating in real-time
- Geofence alerts: highlight boundary crossings with timestamps
- Examples: warehouse crate tracking (route on shop floorplan + time out of fridge), delivery route replay (planned vs actual), patient flow through hospital wards, asset tracking in factory
- Snowflake features: geospatial (H3, ST_DISTANCE), Dynamic Tables for live position updates, AI_COMPLETE for interpreting movement patterns

**Pattern C: Conversational Agent Experience** (Cortex Agents)
- Embedded chat interface where the agent autonomously queries structured data, searches documents, generates charts, and runs code
- UI: chat panel (right sidebar or dedicated page) with typed tool-use cards showing what the agent did (query, search, chart)
- Multi-turn context: agent remembers conversation history and builds on previous answers
- Examples: supply chain analyst ("why was the Manchester delivery late?"), financial controller ("show me cost variance by region and explain the outliers"), compliance officer ("find all policies mentioning data retention and summarise")
- Snowflake features: Cortex Agent (CREATE AGENT), Cortex Analyst (text-to-SQL), Cortex Search (RAG), data_to_chart tool, custom UDF tools

**Pattern D: Real-time Streaming Pipeline**
- Live-updating dashboard where new data appears as it arrives, with downstream AI processing
- UI: streaming indicator (pulse/badge), auto-refreshing charts (poll every N seconds), live event log, anomaly alert toasts
- Pipeline visualisation: source -> ingest -> transform -> serve with live lag indicators
- Examples: IoT sensor monitoring (temperature/vibration stream + anomaly alerts), clickstream analytics (live user behaviour), transaction fraud scoring (streaming transactions scored in real-time)
- Snowflake features: Snowpipe Streaming, Dynamic Tables (TARGET_LAG), ANOMALY_DETECTION on latest window

**Pattern E: Document Intelligence Pipeline**
- Upload or batch-process documents with automatic classification, extraction, and structured output
- UI: upload zone (drag-and-drop or file picker), processing progress, side-by-side original doc + extracted fields
- For batch: document queue with status badges (pending/processing/complete/error), click to review extractions
- Confidence scores on extracted fields, with human-review flagging for low-confidence items
- Examples: invoice processing (vendor/amount/date extraction), contract analysis (clause extraction + risk scoring), medical records (ICD-10 coding), insurance claims (damage assessment from photos + form data)
- Snowflake features: AI_PARSE_DOCUMENT (text + table + image extraction), AI_CLASSIFY (document routing), AI_EXTRACT (structured field extraction), Arctic Extract fine-tuning for domain accuracy

**Pattern F: ML-Powered Prediction and Explanation**
- Forecast, anomaly detection, and automated root-cause analysis with visual overlays
- UI: time-series chart with forecast confidence band (shaded area), anomaly points highlighted in red, contribution waterfall for "why did this change?"
- Interactive: click an anomaly point to trigger CONTRIBUTION_EXPLORER and see the waterfall breakdown
- Examples: demand forecasting (next 90 days + confidence), revenue anomaly investigation ("why did Q3 drop?"), capacity planning (forecast compute/storage needs), churn prediction (risk scores + top contributing factors)
- Snowflake features: FORECAST, ANOMALY_DETECTION, CONTRIBUTION_EXPLORER, TOP_INSIGHTS

**Pattern G: Fine-tuned Domain AI**
- Before/after comparison showing base model vs fine-tuned model on domain-specific tasks
- UI: split view — base model output on left, fine-tuned output on right, with accuracy metrics
- Interactive: paste new input text, see both models respond, highlight differences
- Examples: medical coding (ICD-10 assignment accuracy), legal clause classification, product categorisation for e-commerce, sentiment analysis tuned to brand voice
- Snowflake features: Cortex Fine-tuning (CREATE FINE_TUNING_JOB), AI_COMPLETE with custom model adapter

**Pattern selection rules:**
- The PRD should tag each UC's WOW moment with a pattern letter (A-G) where applicable
- Multiple patterns can combine in a single UC (e.g. Pattern B + F: route tracking with anomaly detection on delivery times)
- Not every UC needs a pattern — some UCs are genuinely best served by well-executed dashboards (Tiers 5-14)
- Patterns A, B, and C create the strongest WOW reactions in customer demos

---

## SECTION 6: LOGO AND BANNER

### Logo Acquisition

Find the company logo from their website homepage (usually top-left). Download using curl:
```bash
curl -sL -o public/logo.svg "<URL>"
```

SVG preferred (scales cleanly). PNG acceptable.

### Banner Component (every page)

```typescript
// components/banner.tsx
import Image from "next/image"

export function Banner({ title, subtitle }: { title: string; subtitle: string }) {
  return (
    <div className="flex items-center justify-between rounded-2xl border border-[rgba(var(--brand-rgb),0.3)] bg-gradient-to-r from-[#0a1628] via-[#0E1117] to-[#0a1f3d] px-10 py-8 mb-6">
      <div>
        <h1 className="text-3xl font-extrabold text-white">{title}</h1>
        <p className="text-[#94A3B8] mt-1 text-sm">{subtitle}</p>
      </div>
      <Image src="/logo.svg" alt="Logo" width={360} height={80} className="opacity-90" />
    </div>
  )
}
```

Logo on RIGHT side, width 300-400px. Fallback gracefully if missing.

---

## PHASE 3: DEMO SCRIPTS (Rich Talk Track)

### 3.1 Script Philosophy

The demo scripts are the PRIMARY vehicle for Snowflake feature messaging. They tell the SE:
- What to click on screen
- What to SAY about the technology underneath
- When to pause for effect
- What question the audience is likely to ask

The app on screen shows BUSINESS RESULTS. The SE's voice adds the TECHNOLOGY NARRATIVE.

### 3.2 Script Structure

Generate 3 self-contained HTML files (target lengths, the defaults that tested well). Every script is written to be read aloud word for word by the presenter; there is no separate read-aloud script (it duplicated the business one):
- **demo_script_business.html** — ~15 min, non-technical audience who may not know the company or the industry; the default video and the script for mixed or senior business audiences
- **demo_script_expert.html** — ~18 min, technical audience
- **demo_script_executive.html** — 5 min, C-suite

#### 3.2.1 Opening and use-case intros (MANDATORY for business and expert)

A presenter or viewer who doesn't know the customer cannot follow a demo that starts on screen one. Both scripts open with a **company overview** (2-3 steps on the landing page, before any click):
1. **Who they are:** what the company does, business model (explain terms like "contract manufacturer", "OEM"), customers, products in concrete examples.
2. **Where and under what rules:** headcount, sites (incl. recent acquisitions), regulation explained in one plain sentence each, source systems and the lack of a central data platform.
3. **The challenges:** one per use-case family, stated as business pain, then the CEO/CFO stakes, then who we are speaking to (champion name and role).

Then, **before each use case**, one intro step said while the page loads: use case number and name, who uses it (persona), the problem in one or two sentences, and what we are about to show.

- **Business** additionally adds a one-sentence **glossary** line the first time each industry term appears (e.g. NCR, CAPA, DHR, first-pass yield, RFQ).
- **Tag the structure** so 3.7 can check it in any demo language: each overview step is `<div class="demo-step" data-kind="overview">` (these come first; the executive script has one, its 2-3 sentences of company framing), each use-case intro is `<div class="demo-step" data-kind="uc-intro" data-uc="UC1">` (UC IDs as in BUILD_PLAN.md), and each business glossary line is wrapped in `<span class="glossary">…</span>` inside the narration. The tags are invisible to the presenter and to pitchlab-demo-recorder.
- **Executive** gets 2-3 sentences of company framing only (keeps 5 minutes).
- **Every fact comes from the PRD** (Company Overview, Discovery Insights, stakeholder table). Never invent headcount, sites, products or dates. These lines count as customer-stated claims and must resolve in DISCOVERY_ANCHORS.md or the PRD.
- **Pacing:** expert and business should not feel rushed. Prefer more steps with one idea each over dense steps; the overview and intros add length on purpose.

### 3.3 Step Format

Each step in the script has three layers:

```html
<div class="demo-step">
    <div class="step-header">Step [N]: [Business title]</div>

    <div class="screen-action">
        <strong>ON SCREEN:</strong> [What the audience sees — reference exact UI elements]
        <br/><em>[CLICK: button label]</em> or <em>[SELECT: dropdown value]</em>
    </div>

    <div class="narration">
        <strong>SAY:</strong>
        "[The presenter's exact words — natural language, conversational tone.
        This is where Snowflake features are named and explained.
        Reference what's on screen: 'Notice the exposure cards update in real-time...'
        Explain the technology: '...because underneath, Cortex AI is running natively
        on governed EU-resident data.']"
    </div>

    <div class="tech-deep-dive">
        <strong>IF ASKED:</strong> [Technical detail the presenter can offer if the
        audience asks how it works — feature names, architecture, competitive positioning]
    </div>

    <div class="timing">[Duration: ~90 seconds]</div>
</div>
```

### 3.4 NARRATE Steps Become Script Sections

Every step classified as NARRATE in Phase 1.6 becomes a narration section in the demo script:

- Competitive positioning -> "IF ASKED" section or closing narration
- Architecture diagrams -> described verbally, not shown on screen
- Sigma/Dataiku integration -> narrated while the dashboard is on screen
- Data residency -> narrated while showing the compliant data flowing

### 3.5 Script Must Reference Actual UI — VERIFIED MANIFEST PROCESS

**This is a hard gate. Do NOT spawn demo script agents until this manifest exists.**

Before generating ANY demo script, you MUST:

1. **Read every page file** (all .tsx files in app/ routes)
2. **Extract a VERIFIED_UI_MANIFEST** containing for each page:
   - Exact KPI labels and their values
   - Exact chart titles and types
   - Exact button labels
   - Exact filter/selector labels and options
   - Exact section headings
   - Layout structure (KPI grid columns, chart placement)
3. **Feed this manifest to EVERY script agent** — all 3 scripts receive the same verified manifest, plus `VERIFIED_FACTS.md` (values confirmed in the deployed app) and `DISCOVERY_ANCHORS.md` (1.1b).
4. **Validate outputs with the two-class claim rule** (below) — run `scripts/check_scripts.py`.

#### Two classes of claim (the rule every script must pass)

| Class | Examples | Must match | How it is said |
|---|---|---|---|
| **On-screen** | KPI values, button labels, hero IDs, before/after values the app shows | VERIFIED_UI_MANIFEST.md / VERIFIED_FACTS.md, and the live tables (3.6) | "Notice the score moves from 87 to 94" |
| **Customer-stated** | Figures and quotes from discovery, the value case, deadlines | DISCOVERY_ANCHORS.md | Attributed: "You told us...", "<name>, you said...", "your own estimate is..." Never presented as something the app calculated. |

Any number or named claim in neither source is a failure. Never drop a customer-stated anchor just because it is not on screen; that is what the anchor list is for. If an anchor contradicts an on-screen value (e.g. the PRD says 93.1% but the app shows 93.0%), the on-screen value wins for anything pointed at, and the anchor is reworded to avoid the clash.

**Values that change while you watch.** A value that moves with refreshes, polling or elapsed time (a live counter, a figure after "refresh 1/2/3", anything stamped by DEMO_NOW()) must be listed in VERIFIED_FACTS.md with the state it belongs to (e.g. "after refresh 3 (final): 18,20 €"; "after refresh 2: 18,09 €"), and wall-clock stamps marked "time-dependent, do not quote". Scripts quote only the final, settled state, and say it on the step where the screen is in that state. The recorder checks each quoted figure on screen with an `expect` action, so an unsettled value fails the take instead of reaching the video.

#### Script-agent brief (mandatory content)

Every script agent prompt MUST include:
- **Inputs to read in full:** VERIFIED_UI_MANIFEST.md, VERIFIED_FACTS.md, DISCOVERY_ANCHORS.md, the PRD's Demo Objective / Discovery Insights / Success Criteria sections, and every UC section (story arc incl. [NARRATE] steps). Give exact line ranges.
- **Reading receipt:** the agent's report must list the files and line ranges it actually read. A report without it, or one that admits skipping the UC sections, is rejected and the agent re-run.
- **Anchor placement:** every anchor tagged for that script must appear on the step it is tagged to (not stacked in an intro). Executive script: Frame, money, deadlines and next step only.
- **Word budget:** SAY ≤ 90 words per step (executive ≤ 70), IF ASKED ≤ 60 words. Anchors replace generic feature narration; they do not add length. Durations must fit the target (business ~15 min, expert ~18, executive 5); reach the longer targets with more steps, not longer ones.
- **Structure (3.2.1):** business and expert open with the company overview steps and have an intro step before every use case; business adds glossary lines. Give the agent the PRD Company Overview section line range for this, and paste the 3.2.1 section (including its tagging rule) verbatim into any per-demo script brief: a brief that paraphrases it can drop it, and the structure gate (3.7) will fail the build.
- **Report:** anchors placed (ID -> step) and any anchor deliberately not used, with the reason.

### 3.6 Data-Backed Narrative Verification — VERIFY HERO CLAIMS AGAINST THE DATABASE

**The UI manifest (3.5) only proves script text matches on-screen labels. It does NOT prove the story beats are real.** A script can correctly quote a KPI label from the manifest while still inventing the underlying scenario (a named account's trend, a depot anomaly, a specific score drop) if that scenario was only ever described in the PRD prose and never actually checked against the seeded rows.

After all 3 scripts are generated, before presenting them as done:

1. **Extract every concrete, checkable claim** from the scripts: named accounts/retailers used as hero scenarios, specific numeric trends ("score dropped from X to Y over N days"), specific alert/depot references, any figure that isn't one of the known hardcoded UI constants already in the manifest.
2. **Query the live Snowflake tables directly** (not the app, the raw seeded data) to confirm each claim:
   - Does the named account/retailer exist with the stated ID?
   - Does the historical trend table actually show that exact trajectory on those dates?
   - Does the alert/anomaly table contain a matching row (depot code, severity, affected retailers, magnitude)?
3. **Fix or regenerate** any script section whose claim doesn't resolve to a real row — either correct the script to match what's actually seeded, or add the missing seed data so the story is true.
4. **Report the spot-check results** (which claims were verified, against which tables) — don't just assert the scripts are "based on real data" without having actually run the queries.

This step exists because it's easy to build a data-seeding step and a script-writing step in parallel (or with different agents) and end up with a script that *sounds* grounded but was never actually cross-checked against what got seeded.

### 3.7 Anchor Coverage Gate (MANDATORY before presenting scripts)

Run `python3 scripts/check_scripts.py` from the app folder. It prints:
1. **Unverified figures** per script: numbers found in neither the verified files nor DISCOVERY_ANCHORS.md (must be 0, except durations/step numbers).
2. **Anchor coverage matrix**: anchor ID x script -> present / missing, using each anchor's key phrase.
3. **Structure (3.2.1)**: business and expert must open with at least 2 `data-kind="overview"` steps, have a `data-kind="uc-intro"` step for every UC in BUILD_PLAN.md, and (business) contain `class="glossary"` lines; executive must open with one `data-kind="overview"` step. Must be PASS for all three.

Threshold: 100% of its tagged anchors for every script (business, expert and executive). An anchor that does not suit a script is untagged for it in DISCOVERY_ANCHORS.md with a reason, never silently dropped. Below threshold: patch the specific missing anchors into the right step (targeted edit, respecting the word budget). A structure FAIL is fixed the same way: add the missing overview, intro or glossary steps with their tags (PRD facts only), never by regenerating the script. Do NOT regenerate whole scripts. Report the final matrix and the structure result to the user. `python3 scripts/test_structure_gate.py` self-tests the gate.

---

## PHASE 3.5: APPLICATION STRUCTURE

The architecture diagram and the consumption estimate are produced inside PitchLab itself. Do NOT generate `architecture.drawio` or `snowflake_consumption_estimate.md` as part of the build.

### Application Directory Structure

```
[company]-demo/
  app/
    layout.tsx                      # Root layout with dark theme
    page.tsx                        # Landing / overview page
    [uc1-slug]/page.tsx             # UC1 dashboard
    [uc2-slug]/page.tsx             # UC2 dashboard
    ...
  components/
    ui/                             # shadcn components (Card, Button, Table, etc.)
    kpi-card.tsx                    # Reusable KPI card component
    chart-theme.ts                  # Recharts dark theme config
  lib/
    snowflake.ts                    # SPCS token auth connection helper
    actions/                        # Server actions (one per UC + shared)
      uc1-actions.ts
      uc2-actions.ts
      ...
  public/
    logo.svg                        # Customer logo
  setup/
    01_create_database.sql
    02_create_tables.sql
    03_load_data.sql
    04_create_views.sql             # Secure views, Time Travel views
    05_create_procedures.sql        # Stored procedures for ACTION steps
    CLEANUP.sql                     # DROP DATABASE for teardown
  demo_scripts/
    demo_script_business.html
    demo_script_expert.html
    demo_script_executive.html
  app.yml                           # SAR deployment manifest
  snowflake.yml                     # snow CLI config
  package.json
  tailwind.config.ts
  tsconfig.json
```

---

## EXECUTION CHECKLIST

```
[ ] Phase 1.1: Parse PRD — extract company, PRD mode, UCs, WOW moments, data spec, build plan
[ ] Phase 1.1b: Write demo_scripts/DISCOVERY_ANCHORS.md (frame, customer figures, stakeholder tests, deal gates, deadlines, next step) and show it in 1.3
[ ] Phase 1.2: Identify primary persona per UC
[ ] Phase 1.3: Present summary -> confirm with user
[ ] Phase 1.4: Apply mode + scope budget (demo: auto-fold breadth; full: offer WOW slice first)
[ ] Phase 1.5: Write BUILD_PLAN.md + setup/CLEANUP.sql, show plan card, create live todo list
[ ] Phase 1.6: Classify ALL story arc steps as APP / ACTION / NARRATE + dependency map
[ ] Phase 2.1: scripts/bootstrap.sh (template copy, non-interactive installs), set brand colours
[ ] Phase 2.2: Create DB/schema -> Create tables (incl. dependency objects) -> Load data -> Validate data -> Build SCHEMA_MANIFEST
[ ] Phase 2.3: Create lib/snowflake.ts connection helper
[ ] Phase 2.4: Spawn parallel page agents (Build Spec + checklist per UC, incl. demo language and direction per 3.10)
[ ] Phase 2.5: Validation (anti-shortcut S1-S6, grep checks, per-UC WOW, coverage matrix)
[ ] Phase 2.6: Build -> snow app deploy -> Verify app loads
[ ] Phase 3: Extract VERIFIED_UI_MANIFEST from all built .tsx files
[ ] Phase 3: Generate 4 rich demo scripts in the demo language — feed manifest to ALL agents
[ ] Phase 3.2.1: business/expert open with a PRD-grounded company overview and have an intro before every use case; business has glossary lines; executive opens with 2-3 sentences of company framing; steps tagged data-kind="overview" / data-kind="uc-intro" data-uc="UCn", glossary in <span class="glossary">; lengths ~15/18 min, executive 5
[ ] Optional: offer to record narrated MP4s of the scripts with the pitchlab-demo-recorder skill
[ ] Phase 3.6: Spot-check every named hero scenario/trend/claim against live Snowflake tables
[ ] Phase 3.7: python3 scripts/check_scripts.py — 0 unverified figures; anchor coverage 100% for business, expert and executive; structure PASS for all three scripts; patch gaps, don't regenerate
[ ] Final verification: UI, seeded data, AI output and scripts in the demo language (RTL mirrored where applicable); every page is a functional tool, zero SF text visible, every WOW moment clickable with its hero record
[ ] Throughout: heartbeat at every phase boundary / 5 min, BUILD_PLAN.md updated, no command without timeout_ms
```

---

## IMPORTANT RULES

### Do's
- Design each page for its primary persona's daily workflow
- Use filters and selectors as the primary interaction pattern
- Lead every page with a rich Recharts chart
- Make AI buttons do specific, useful things (recommend, draft, explain)
- Put ALL Snowflake messaging in the demo script talk track
- Show business outcomes, metrics, and actionable data
- Use the company's brand colour consistently
- Download and display the company's actual logo
- Use server components for data fetching, client components for interactivity
- Use shadcn/ui components for consistent, polished UI

### Don'ts
- DON'T put "Snowflake", "Cortex", "Horizon" anywhere in the app UI
- DON'T use step buttons or progressive disclosure
- DON'T build competitive comparison tables in the app
- DON'T build data lineage or architecture diagrams in the app
- DON'T add a generic "Ask Cortex AI" text input
- DON'T explain features in the app — the presenter does that
- DON'T label buttons with technology names ("Run Cortex Query")
- DON'T show raw SQL, code blocks, or technical implementation detail
- DON'T use API routes for data — use server actions
- DON'T put "use server" in component files — keep server actions in lib/actions/
- DON'T use the pages/ directory — App Router only
- DON'T run any command that can prompt (create-next-app, shadcn init, npm init) or any command without a timeout
- DON'T go quiet: no more than 5 minutes without a status line to the user
- DON'T cut or simplify WOW moments to save time — cut breadth instead
