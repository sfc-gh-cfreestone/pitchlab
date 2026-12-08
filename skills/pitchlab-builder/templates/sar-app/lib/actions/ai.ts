"use server"
import { querySnowflake } from "@/lib/snowflake"

// Model is server-side config only; never shown in the UI.
const AI_MODEL = "claude-sonnet-4-6"
// Scenario date the demo is set on (keep in sync with DEMO_NOW() in setup/00_demo_clock.sql).
const DEMO_DATE = "__DEMO_DATE_DMY__"

/** Generates a business narrative from page context. Returns plain text for an AiCard. */
export async function generateInsight(instruction: string, context: string, maxTokens = 900): Promise<string> {
  const prompt = `You are an analyst inside the customer's operations hub.
Write for a busy executive: specific, quantified, no preamble, plain text only (no markdown: no **bold**, no # headings, no tables), short paragraphs or "- " bullets. Dates DD/MM/YYYY. Today is ${DEMO_DATE}.
Use only figures, counts and time periods that appear in DATA; never invent or alter a number, date range or time span.
Never mention software vendors, platforms, AI models or how the analysis was produced.

TASK: ${instruction}

DATA:
${context.slice(0, 24000)}`
  // AI_COMPLETE (not SNOWFLAKE.CORTEX.COMPLETE). max_tokens is clamped server-side, so interpolating it is safe.
  const rows = await querySnowflake(
    `SELECT AI_COMPLETE(model => ?, prompt => ?, model_parameters => {'max_tokens': ${Math.min(Math.max(Math.round(maxTokens), 100), 4000)}, 'temperature': 0.2}) AS RESPONSE`,
    [AI_MODEL, prompt]
  )
  return String(rows[0]?.RESPONSE ?? "")
    .replace(/^"|"$/g, "")
    .replace(/\\n/g, "\n")
    .replace(/\*\*(.+?)\*\*/g, "$1") // strip bold markers
    .replace(/^#{1,6}\s+/gm, "")     // strip heading markers
    .replace(/^\s*\*\s+/gm, "- ")    // normalise bullets
    .trim()
}

/** Demo clock for client display: current time of day on the scenario date. Never use bare new Date() for shown timestamps. */
export async function demoNowIso(): Promise<string> {
  const [d, m, y] = DEMO_DATE.split("/").map(Number)
  const now = new Date()
  now.setFullYear(y, m - 1, d)
  return now.toISOString()
}
