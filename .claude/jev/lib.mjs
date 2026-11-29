// Shared helpers for the Jev rule-check hook and the Jev skills.
// No dependencies: Node 20+ (global fetch, AbortController).
//
// Calls TypeSafe's API directly: POST https://api.typesafe.ai/v1/systemone (docs.typesafe.ai/api).
// Key lookup, first match wins:
//   JEV_API_KEY or TYPESAFE_API_KEY env var
//   ~/.config/jev/api_key (one line, chmod 600)
// Optional: JEV_ENDPOINT, JEV_MODEL, JEV_TIMEOUT_MS. Set JEV_GATE=off to turn the hook off.

import fs from "node:fs";
import os from "node:os";
import path from "node:path";

const here = path.dirname(new URL(import.meta.url).pathname);
export const projectRoot = process.env.CLAUDE_PROJECT_DIR || path.resolve(here, "..", "..");
export const logPath = path.join(here, "jev.log");

export const ENDPOINT = process.env.JEV_ENDPOINT || "https://api.typesafe.ai/v1/systemone";
export const MODEL = process.env.JEV_MODEL || "jev-1.14.0";
const TIMEOUT_MS = Number(process.env.JEV_TIMEOUT_MS || 6000);

export function loadRules() {
  return JSON.parse(fs.readFileSync(path.join(here, "rules.json"), "utf8"));
}

export function apiKey() {
  const fromEnv = process.env.JEV_API_KEY || process.env.TYPESAFE_API_KEY;
  if (fromEnv) return fromEnv.trim();
  try {
    return fs.readFileSync(path.join(os.homedir(), ".config", "jev", "api_key"), "utf8").trim() || null;
  } catch {
    return null;
  }
}

// Minimal glob: ** (any depth), * (within a segment), ? (one char).
export function globToRegExp(glob) {
  let re = "";
  for (let i = 0; i < glob.length; i++) {
    const c = glob[i];
    if (c === "*" && glob[i + 1] === "*") {
      const slash = glob[i + 2] === "/";
      re += slash ? "(?:.*/)?" : ".*";
      i += slash ? 2 : 1;
    } else if (c === "*") re += "[^/]*";
    else if (c === "?") re += "[^/]";
    else re += c.replace(/[.+^${}()|[\]\\]/g, "\\$&");
  }
  return new RegExp(`^${re}$`);
}

export const matchesAny = (rel, globs = []) => globs.some((g) => globToRegExp(g).test(rel));

export function clip(text, max) {
  if (!text || text.length <= max) return text || "";
  const half = Math.floor(max / 2);
  return `${text.slice(0, half)}\n…[${text.length - max} chars cut]…\n${text.slice(-half)}`;
}

export function log(entry) {
  try {
    fs.appendFileSync(logPath, JSON.stringify({ at: new Date().toISOString(), ...entry }) + "\n");
  } catch {
    /* logging is best-effort */
  }
}

// TypeSafe bills input tokens only: $0.042 per million (docs.typesafe.ai/models).
const USD_PER_INPUT_TOKEN = 0.042 / 1e6;

// One Jev call. Returns { answers, ms, tokens, cost }. Throws on transport or API errors;
// callers decide whether that fails open (the hook) or reports (the skills).
export async function decide({ state, questions }) {
  const key = apiKey();
  if (!key) throw Object.assign(new Error("no Jev API key"), { code: "NO_KEY" });
  const started = Date.now();
  const res = await fetch(ENDPOINT, {
    method: "POST",
    headers: { Authorization: `Bearer ${key}`, "Content-Type": "application/json" },
    body: JSON.stringify({ model: MODEL, state, questions }),
    signal: AbortSignal.timeout(TIMEOUT_MS),
  });
  const ms = Date.now() - started;
  if (!res.ok) {
    const detail = (await res.text().catch(() => "")).slice(0, 300);
    throw Object.assign(new Error(`Jev HTTP ${res.status}: ${detail}`), { code: `HTTP_${res.status}` });
  }
  const body = await res.json();
  if (!body || typeof body.answers !== "object") throw new Error("Jev response had no answers");
  const tokens = body.usage?.input_tokens;
  const cost = typeof tokens === "number" ? Number((tokens * USD_PER_INPUT_TOKEN).toFixed(8)) : undefined;
  return { answers: body.answers, ms, tokens, cost };
}

// Probability of "yes" for a noul answer, or null if the shape is unexpected.
export function yesProbability(answer) {
  const p = answer?.noul ?? answer?.probability ?? answer?.value;
  return typeof p === "number" && p >= 0 && p <= 1 ? p : null;
}
