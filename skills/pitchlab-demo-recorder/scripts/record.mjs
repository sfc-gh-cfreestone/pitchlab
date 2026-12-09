// PitchLab recorder: screencast of a web app with fake cursor, synced to per-beat narration clips.
// Run from the recording folder (containing recording.config.json and steps.<variant>.json):
//   node record.mjs --login                 one-time interactive sign-in, saves auth.json
//   node record.mjs <variant>               records out/<variant>/*.webm + timeline.json
import { chromium } from "playwright"
import fs from "fs"
import path from "path"
import { spawnSync } from "child_process"

// Every status line carries a wall-clock time, so a slow step is distinguishable from a stuck one.
const _log = console.log
console.log = (...a) => _log(`[${new Date().toTimeString().slice(0, 8)}]`, ...a)

const HERE = process.cwd()
const CFG = JSON.parse(fs.readFileSync(path.join(HERE, "recording.config.json"), "utf8"))
const APP = CFG.app_url.replace(/\/$/, "")
const READY = CFG.ready_text // text visible on the landing page once the app has loaded
const AUTH = path.join(HERE, "auth.json")
const VIEW = { width: 1600, height: 900 }
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))

// ---------------------------------------------------------------- login
if (process.argv.includes("--login")) {
  const browser = await chromium.launch({ headless: false })
  const ctx = await browser.newContext({ viewport: VIEW })
  const page = await ctx.newPage()
  await page.goto(APP)
  console.log("Sign in to Snowflake in the opened window (waiting up to 10 minutes)...")
  await page.waitForURL((u) => u.host === new URL(APP).host, { timeout: 600000 })
  await page.getByText(READY).first().waitFor({ timeout: 600000 })
  await ctx.storageState({ path: AUTH })
  console.log("Saved session to", AUTH)
  await browser.close()
  process.exit(0)
}

// ---------------------------------------------------------------- record
const variant = process.argv[2]
if (!variant) { console.error("usage: node record.mjs <variant> | --login"); process.exit(2) }
const OUT = path.join(HERE, "out", variant)
const steps = JSON.parse(fs.readFileSync(path.join(HERE, `steps.${variant}.json`), "utf8"))
const durations = JSON.parse(fs.readFileSync(path.join(OUT, "durations.json"), "utf8"))
fs.mkdirSync(OUT, { recursive: true })

// Verified demo reset (reset.py): never record against a dirty demo. Enabled by "reset_sql" in the config.
const RESET = path.join(path.dirname(new URL(import.meta.url).pathname), "reset.py")
// --no-reset: a partial test take that builds on data an earlier take created (never use it for a final take).
const NO_RESET = process.argv.includes("--no-reset")
function resetDemo(when) {
  if (!CFG.reset_sql) return true
  if (NO_RESET) { console.log(`[reset ${when}] SKIPPED (--no-reset)`); return true }
  const r = spawnSync("python3", [fs.existsSync(path.join(HERE, "reset.py")) ? path.join(HERE, "reset.py") : RESET],
    { cwd: HERE, stdio: ["ignore", "pipe", "pipe"], encoding: "utf8" })
  console.log(`[reset ${when}] ${(r.stdout || "").trim().split("\n").pop()}`)
  return r.status === 0
}
if (!resetDemo("before")) {
  console.error("RESET_FAILED: the demo could not be reset, so nothing was recorded. Fix the connection and re-run.")
  process.exit(5)
}

// Fake cursor + click ripple, re-injected on every document. Position survives navigation via sessionStorage.
const CURSOR_JS = `
(() => {
  if (window.__cursorReady) return; window.__cursorReady = true;
  const boot = () => {
    const c = document.createElement('div');
    c.id = '__demo_cursor';
    c.innerHTML = '<svg width="28" height="28" viewBox="0 0 24 24"><path d="M3 2 L3 20 L8 15.5 L11.5 22 L14.5 20.5 L11 14 L18 14 Z" fill="#ffffff" stroke="#111" stroke-width="1.4" stroke-linejoin="round"/></svg>';
    const p = JSON.parse(sessionStorage.getItem('__cur') || '{"x":800,"y":450}');
    Object.assign(c.style, { position:'fixed', left:'0', top:'0', zIndex:'2147483647', pointerEvents:'none',
      transform:'translate('+p.x+'px,'+p.y+'px)', transition:'transform 0ms', filter:'drop-shadow(0 2px 3px rgba(0,0,0,.5))' });
    document.documentElement.appendChild(c);
    const st = document.createElement('style');
    st.textContent = 'nextjs-portal{display:none!important} ::-webkit-scrollbar{width:0;height:0} @keyframes __rip{from{transform:translate(-50%,-50%) scale(.2);opacity:.9}to{transform:translate(-50%,-50%) scale(1.6);opacity:0}}';
    document.documentElement.appendChild(st);
    window.__moveCursor = (x, y, ms) => { c.style.transition = 'transform ' + ms + 'ms cubic-bezier(.45,.05,.25,1)';
      c.style.transform = 'translate(' + x + 'px,' + y + 'px)'; sessionStorage.setItem('__cur', JSON.stringify({x, y})); };
    window.__ripple = (x, y) => { const r = document.createElement('div');
      Object.assign(r.style, { position:'fixed', left:x+'px', top:y+'px', width:'46px', height:'46px', borderRadius:'50%',
        border:'3px solid #3b7bff', background:'rgba(59,123,255,.25)', zIndex:'2147483646', pointerEvents:'none',
        animation:'__rip 550ms ease-out forwards' });
      document.documentElement.appendChild(r); setTimeout(() => r.remove(), 600); };
  };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot); else boot();
})();`

const browser = await chromium.launch({ headless: false })
const ctx = await browser.newContext({
  viewport: VIEW, storageState: AUTH, recordVideo: { dir: OUT, size: VIEW },
})
await ctx.addInitScript(CURSOR_JS)
const page = await ctx.newPage()
const t0 = Date.now()
const now = () => (Date.now() - t0) / 1000
let cur = { x: 800, y: 450 }

async function ensureCursor() {
  await page.waitForFunction(() => typeof window.__moveCursor === "function", null, { timeout: 15000 })
}
async function glideTo(loc) {
  await loc.scrollIntoViewIfNeeded({ timeout: 15000 })
  await sleep(250)
  const b = await loc.boundingBox()
  if (!b) throw new Error("no bounding box")
  const x = Math.round(b.x + Math.min(b.width / 2, 120)), y = Math.round(b.y + b.height / 2)
  const dist = Math.hypot(x - cur.x, y - cur.y)
  const ms = Math.round(Math.min(1100, Math.max(450, dist * 0.9)))
  await ensureCursor()
  await page.evaluate(([x, y, ms]) => window.__moveCursor(x, y, ms), [x, y, ms])
  await page.mouse.move(x, y, { steps: 20 })
  await sleep(ms + 120)
  cur = { x, y }
  return { x, y }
}
async function clickAt(loc) {
  const { x, y } = await glideTo(loc)
  await page.evaluate(([x, y]) => window.__ripple(x, y), [x, y])
  await sleep(180)
  await page.mouse.click(x, y)
}
function locate(a) {
  // Text and css matches skip hidden copies (closed dialogs, inactive tabs); role queries already ignore hidden elements.
  if (a.css) { const l = page.locator(a.css).filter({ hasText: a.text, visible: true }); return a.first ? l.first() : l.last() }
  if (a.role) {
    const l = page.getByRole(a.role, { name: a.text, exact: !!a.exact })
    return a.last ? l.last() : l.first()
  }
  return page.getByText(a.text, { exact: !!a.exact }).filter({ visible: true }).first()
}
async function smoothScroll(js) {
  await page.evaluate(js)
  await sleep(900)
}

async function run(a) {
  const to = a.timeout ?? 30000
  // An optional target that is not on screen within a few seconds is skipped (see the step loop), not waited for.
  if (a.optional && a.text) await locate(a).waitFor({ state: "visible", timeout: a.timeout ?? 4000 })
  switch (a.do) {
    case "navigate": await page.goto(APP + a.path, { waitUntil: "domcontentloaded" }); await ensureCursor(); break
    // Wait for a VISIBLE match: the same text often also sits in a hidden copy (e.g. a closed dialog), and .first()
    // alone would wait on that hidden one until the timeout. "any": [texts] waits for whichever appears first (e.g. a
    // dialog's done title, or the result itself when the dialog closes on its own).
    case "waitText": {
      const texts = a.any ?? [a.text]
      let l = page.getByText(texts[0]).filter({ visible: true })
      for (const t of texts.slice(1)) l = l.or(page.getByText(t).filter({ visible: true }))
      await l.first().waitFor({ state: "visible", timeout: to })
      break
    }
    // A figure the narration speaks must be on screen (values that depend on timing or refresh can differ per take).
    case "expect":
      try { await page.getByText(a.text).filter({ visible: true }).first().waitFor({ state: "visible", timeout: a.timeout ?? 8000 }) }
      catch { throw new Error(`narration says "${a.text}" but it is not on screen; check the frame and fix the say text or the timing`) }
      break
    case "pause": await sleep(a.ms); break
    case "hover": await glideTo(locate(a)); break
    case "click": await clickAt(locate(a)); break
    case "clickLink": await clickAt(page.getByRole("link", { name: a.text, exact: true }).first()); await page.waitForLoadState("domcontentloaded"); await ensureCursor(); break
    case "tab": await clickAt(page.getByRole("tab", { name: a.text })); break
    case "select": {
      await clickAt(page.getByRole("combobox").filter({ hasText: a.current }).first())
      await sleep(500)
      await clickAt(page.getByRole("option", { name: a.option }))
      break
    }
    case "scrollTo": {
      const l = locate(a)
      await l.waitFor({ timeout: to })
      await l.evaluate((el) => el.scrollIntoView({ behavior: "smooth", block: "center" }))
      await sleep(1000)
      break
    }
    case "scrollTop": await smoothScroll(() => window.scrollTo({ top: 0, behavior: "smooth" })); break
    case "scrollBy": await smoothScroll(`window.scrollBy({top:${a.y},behavior:'smooth'})`); break
    case "key": await page.keyboard.press(a.key); await sleep(400); break
    // Fill a text field: find it by its label, placeholder (a substring is enough) or the usual locate() fields, click
    // into it, clear it, then type `value` key by key so viewers see it, or paste it at once with "paste": true (long notes).
    case "type": {
      const field = a.label ? page.getByLabel(a.label, { exact: !!a.exact }).first()
        : a.placeholder ? page.getByPlaceholder(a.placeholder, { exact: !!a.exact }).first()
        : locate(a)
      await clickAt(field)
      await field.fill("")
      if (a.paste) await field.fill(a.value)
      else await field.pressSequentially(a.value, { delay: a.delay ?? 35 })
      await sleep(300)
      break
    }
    default: throw new Error("unknown action " + a.do)
  }
}

// Warm-up: load landing page before step 1 (trimmed from the final video)
await page.goto(APP + "/", { waitUntil: "domcontentloaded" })
await page.getByText(READY).first().waitFor({ timeout: 60000 }).catch(() => {
  console.error("SESSION_EXPIRED: landing page not reached (likely sign-in). Run: node record.mjs --login"); process.exit(3)
})
await ensureCursor()
await sleep(1500)

const timeline = []
let failures = 0
for (const s of steps) {
  // A step is either one block of actions (narration = whole step) or a list of beats, where each beat's
  // narration clip starts exactly when its first action (usually the cursor move + click it describes) begins.
  const beats = s.beats ?? [{ actions: s.actions }]
  console.log(`[${now().toFixed(1)}s] step ${s.step}: ${s.title}`)
  for (let b = 0; b < beats.length; b++) {
    const d = durations.find((x) => x.step === s.step && (x.beat ?? 1) === b + 1)
    const start = now()
    for (const a of beats[b].actions ?? []) {
      try { await run(a) } catch (e) {
        // "optional": the target only sometimes appears (e.g. a warning dialog): skip it without counting a failure.
        if (a.optional) { console.log(`   - ${a.do} "${a.text ?? ""}" skipped (optional, not shown)`); continue }
        failures++; console.log(`   ! ${a.do} "${a.text ?? a.path ?? ""}" failed: ${e.message.split("\n")[0]}`)
      }
    }
    const gap = beats[b].gap ?? (s.beats ? (b === beats.length - 1 ? 0.9 : 0.35) : 0.8)
    if (failures >= 4 && !(await page.getByRole("link").first().isVisible().catch(() => false))) {
      console.error("ABORT: app no longer reachable (session expired?). Run --login and re-take."); process.exit(4)
    }
    const minEnd = start + (d ? d.seconds : 0) + gap
    while (now() < minEnd) await sleep(100)
    timeline.push({ step: s.step, beat: b + 1, start, end: now(), audio: d?.file })
  }
}
await sleep(1500)
const videoPath = await page.video().path()
await ctx.close()
await browser.close()
fs.writeFileSync(path.join(OUT, "timeline.json"), JSON.stringify({ video: videoPath, total: now(), failures, steps: timeline }, null, 2))
console.log("failed actions:", failures)
console.log("video:", videoPath)
if (!resetDemo("after")) console.error("WARNING: post-take reset failed; run python3 reset.py before the next take.")
