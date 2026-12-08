// Render the intro title card PNG (Homebrew ffmpeg has no drawtext).  node title_card.mjs "<title>" "<subtitle>" <out.png> [#accent]
import { chromium } from "playwright"
const [, , title = "Demo", subtitle = "Demo walkthrough", out = "intro.png", accent = "#8fb4ff"] = process.argv
const esc = (s) => s.replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c])
const b = await chromium.launch()
const p = await b.newPage({ viewport: { width: 1920, height: 1080 } })
await p.setContent(`<html><body style="margin:0;height:100vh;display:flex;flex-direction:column;align-items:center;justify-content:center;
  background:radial-gradient(circle at 50% 40%,#0d2048,#0a1628);font-family:Helvetica,Arial,sans-serif">
  <div style="font-size:84px;font-weight:800;color:#fff;letter-spacing:1px;text-align:center">${esc(title)}</div>
  <div style="margin-top:28px;font-size:40px;color:${esc(accent)};text-align:center">${esc(subtitle)}</div></body></html>`)
await p.screenshot({ path: out })
await b.close()
