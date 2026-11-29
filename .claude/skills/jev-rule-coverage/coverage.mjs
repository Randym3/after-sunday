#!/usr/bin/env node
// Which product rules in .claude/jev/rules.json ("coverage") have a test?
//
//   node .claude/skills/jev-rule-coverage/coverage.mjs            # all rules, markdown table
//   node .claude/skills/jev-rule-coverage/coverage.mjs --rule ID  # one rule
//   node .claude/skills/jev-rule-coverage/coverage.mjs --dry-run  # keyword candidates only, no Jev call
//   ... --json                                                     # machine-readable output
//
// Step 1 (local): pull every test function out of api/tests and web test files,
//   rank them by keyword overlap with each rule, keep the top 30.
// Step 2 (Jev): one call per rule with two questions:
//   covered (noul)  - does any listed test assert this rule?
//   best (choice)   - which test checks it most directly (or "none")?
// Jev can be wrong. Treat the result as a shortlist and open the tests before trusting it.

import fs from "node:fs";
import path from "node:path";
import { loadRules, projectRoot, decide, yesProbability, apiKey, log } from "../../jev/lib.mjs";

const args = process.argv.slice(2);
const flag = (name) => args.includes(name);
const ruleFilter = args.includes("--rule") ? args[args.indexOf("--rule") + 1] : null;
// Keep state small: TypeSafe caps each question at 32k tokens (state plus question) unless
// long-context mode is turned on, and that mode is slower and less accurate.
const MAX_CANDIDATES = 30;
const BODY_CHARS = 600;

function walk(dir, keep, out = []) {
  let entries = [];
  try {
    entries = fs.readdirSync(dir, { withFileTypes: true });
  } catch {
    return out;
  }
  for (const e of entries) {
    if (e.name === "node_modules" || e.name === "__pycache__" || e.name.startsWith(".")) continue;
    const full = path.join(dir, e.name);
    if (e.isDirectory()) walk(full, keep, out);
    else if (keep(e.name)) out.push(full);
  }
  return out;
}

// Python: top-level or class-level `def test_*`, body = following lines until dedent.
function pythonTests(file) {
  const lines = fs.readFileSync(file, "utf8").split("\n");
  const tests = [];
  for (let i = 0; i < lines.length; i++) {
    const m = /^(\s*)(?:async\s+)?def\s+(test_\w+)\s*\(/.exec(lines[i]);
    if (!m) continue;
    const indent = m[1].length;
    let j = i + 1;
    while (j < lines.length && (lines[j].trim() === "" || lines[j].search(/\S/) > indent)) j++;
    tests.push({ file, name: m[2], line: i + 1, body: lines.slice(i, j).join("\n") });
  }
  return tests;
}

// JS/TS: it("...") / test("...") blocks, body = next ~25 lines.
function jsTests(file) {
  const lines = fs.readFileSync(file, "utf8").split("\n");
  const tests = [];
  lines.forEach((l, i) => {
    const m = /\b(?:it|test)\s*\(\s*(['"`])(.+?)\1/.exec(l);
    if (m) tests.push({ file, name: m[2], line: i + 1, body: lines.slice(i, i + 25).join("\n") });
  });
  return tests;
}

function collectTests() {
  const py = walk(path.join(projectRoot, "api", "tests"), (n) => /^test_.*\.py$/.test(n)).flatMap(pythonTests);
  const js = walk(path.join(projectRoot, "web", "src"), (n) => /\.(test|spec)\.(t|j)sx?$/.test(n)).flatMap(jsTests);
  return [...py, ...js].map((t) => ({ ...t, rel: path.relative(projectRoot, t.file).split(path.sep).join("/") }));
}

function candidatesFor(rule, tests) {
  const kws = (rule.keywords || []).map((k) => k.toLowerCase());
  return tests
    .map((t) => {
      const hay = `${t.rel} ${t.name} ${t.body}`.toLowerCase();
      const score = kws.reduce((s, k) => s + (hay.includes(k) ? (t.name.toLowerCase().includes(k) ? 3 : 1) : 0), 0);
      return { ...t, score };
    })
    .filter((t) => t.score > 0)
    .sort((a, b) => b.score - a.score)
    .slice(0, MAX_CANDIDATES);
}

async function judge(rule, candidates) {
  const tests = {};
  const criteria = {};
  candidates.forEach((t, i) => {
    const id = `t${i + 1}`;
    tests[id] = `${t.rel}::${t.name}\n${t.body.slice(0, BODY_CHARS)}`;
    criteria[id] = `${t.rel}::${t.name}`;
  });
  criteria.none = "None of the listed tests checks this rule";
  const { answers, ms, cost } = await decide({
    state: { rule: rule.rule, tests },
    questions: {
      covered: {
        type: "noul",
        instructions:
          "Does at least one test in `tests` call the code and assert the behavior described in `rule`? " +
          "A test that only touches the same feature without checking this exact behavior does not count.",
      },
      best: {
        type: "choice",
        instructions: "Which test in `tests` most directly asserts the behavior in `rule`? Pick none if no test asserts it.",
        criteria,
      },
    },
  });
  const p = yesProbability(answers.covered);
  const pick = answers.best?.choice;
  const best = pick && pick !== "none" ? candidates[Number(pick.slice(1)) - 1] : null;
  log({ hook: "coverage", rule: rule.id, p, best: best ? `${best.rel}::${best.name}` : null, ms, cost });
  return { p, best, confidence: answers.best?.confidence ?? null };
}

const verdict = (p) => (p === null ? "unknown" : p >= 0.8 ? "covered" : p >= 0.4 ? "unsure" : "missing");

async function main() {
  const rules = (loadRules().coverage || []).filter((r) => !ruleFilter || r.id === ruleFilter);
  if (!rules.length) {
    console.error(ruleFilter ? `No coverage rule with id "${ruleFilter}".` : "No coverage rules in .claude/jev/rules.json.");
    process.exit(2);
  }
  const tests = collectTests();
  const dry = flag("--dry-run");
  if (!dry && !apiKey()) {
    console.error(
      "No Jev API key (JEV_API_KEY, TYPESAFE_API_KEY, or ~/.config/jev/api_key). " +
        "Re-run with --dry-run to see keyword candidates only.",
    );
    process.exit(3);
  }

  const results = await Promise.all(
    rules.map(async (rule) => {
      const candidates = candidatesFor(rule, tests);
      if (!candidates.length) return { rule, verdict: "missing", note: "no test mentions the rule's keywords", candidates };
      if (dry) return { rule, verdict: "dry-run", candidates };
      try {
        const r = await judge(rule, candidates);
        return { rule, verdict: verdict(r.p), ...r, candidates };
      } catch (err) {
        return { rule, verdict: "error", note: String(err.message || err), candidates };
      }
    }),
  );

  if (flag("--json")) {
    const slim = results.map(({ candidates, best, ...r }) => ({
      ...r,
      rule: r.rule.id,
      best: best ? `${best.rel}::${best.name}:${best.line}` : null,
      candidates: candidates.slice(0, 5).map((c) => `${c.rel}::${c.name}:${c.line}`),
    }));
    console.log(JSON.stringify(slim, null, 2));
    return;
  }

  console.log(`Scanned ${tests.length} tests.${dry ? " Dry run: keyword candidates only, Jev not called." : ""}\n`);
  console.log("| Rule | Verdict | p(covered) | Best test | Top keyword candidates |");
  console.log("|---|---|---|---|---|");
  for (const r of results) {
    const where = r.best ? `\`${r.best.rel}:${r.best.line}\` ${r.best.name}` : null;
    const best = where ? (r.verdict === "missing" ? `closest: ${where}` : where) : r.note || "-";
    const top = r.candidates.slice(0, 3).map((c) => `${c.name}`).join(", ") || "-";
    const p = typeof r.p === "number" ? r.p.toFixed(2) : "-";
    console.log(`| ${r.rule.id} | ${r.verdict} | ${p} | ${best} | ${top} |`);
  }
}

main();
