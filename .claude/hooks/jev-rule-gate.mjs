#!/usr/bin/env node
// PreToolUse hook for Edit | Write | MultiEdit.
// Checks each proposed change against the "gate" rules in .claude/jev/rules.json:
//   kind "pattern": local regex check on the added text, no network.
//   kind "jev": one Jev yes/no question per rule. Blocks when p(breaks rule) >= threshold.
// Fails open: with no key, on timeouts, or on API errors the edit goes ahead (and is logged).

import fs from "node:fs";
import path from "node:path";
import { loadRules, matchesAny, clip, decide, yesProbability, log, projectRoot, apiKey } from "../jev/lib.mjs";

const emit = (obj) => process.stdout.write(JSON.stringify(obj));

function readStdin() {
  try {
    return JSON.parse(fs.readFileSync(0, "utf8") || "{}");
  } catch {
    return {};
  }
}

// Returns { before, after } text for the change the tool is about to make.
function changeOf(toolName, input, absPath) {
  if (toolName === "Edit") return { before: input.old_string || "", after: input.new_string || "" };
  if (toolName === "MultiEdit") {
    const edits = Array.isArray(input.edits) ? input.edits : [];
    return {
      before: edits.map((e) => e.old_string || "").join("\n…\n"),
      after: edits.map((e) => e.new_string || "").join("\n…\n"),
    };
  }
  if (toolName === "Write") {
    let before = "";
    try {
      before = fs.readFileSync(absPath, "utf8");
    } catch {
      /* new file */
    }
    return { before, after: input.content || "" };
  }
  return null;
}

const count = (text, re) => (text.match(new RegExp(re.source, "g")) || []).length;

async function main() {
  if ((process.env.JEV_GATE || "").toLowerCase() === "off") return;

  const payload = readStdin();
  const input = payload.tool_input || {};
  const absPath = input.file_path;
  if (!absPath) return;

  const root = payload.cwd && !process.env.CLAUDE_PROJECT_DIR ? payload.cwd : projectRoot;
  const rel = path.relative(root, path.resolve(absPath)).split(path.sep).join("/");
  if (rel.startsWith("..")) return; // outside the project

  const config = loadRules();
  if (matchesAny(rel, config.exclude)) return;

  const change = changeOf(payload.tool_name, input, absPath);
  if (!change || !change.after) return;

  const rules = (config.gate || []).filter((r) => matchesAny(rel, r.paths) && !matchesAny(rel, r.except));
  if (!rules.length) return;

  const broken = [];

  // Pattern rules: block only when the change adds matches (pre-existing ones don't count).
  for (const r of rules.filter((r) => r.kind === "pattern")) {
    const re = new RegExp(r.pattern, "i");
    if (count(change.after, re) > count(change.before, re)) {
      broken.push({ id: r.id, how: "pattern", text: r.message || r.rule });
    }
  }

  // Jev rules: only ask when the change or path mentions something the rule is about.
  const jevRules = rules.filter(
    (r) => r.kind === "jev" && (!r.trigger || new RegExp(r.trigger, "i").test(`${rel}\n${change.before}\n${change.after}`)),
  );

  if (jevRules.length && apiKey()) {
    const questions = {};
    for (const r of jevRules) {
      questions[r.id] = {
        type: "noul",
        instructions:
          `Rule: ${r.rule}\n\n` +
          "Does the change in `after` (compared with `before`, in file `file`) itself introduce code that breaks this rule? " +
          "Answer yes only if the added or modified lines break the rule. " +
          "Answer no if the change is unrelated to the rule, leaves existing behavior unchanged, or makes the code follow the rule.",
      };
    }
    const state = { file: rel, before: clip(change.before, 9000), after: clip(change.after, 12000) };
    try {
      const { answers, ms, cost } = await decide({ state, questions });
      for (const r of jevRules) {
        const p = yesProbability(answers[r.id]);
        log({ hook: "gate", file: rel, rule: r.id, p, ms, cost });
        if (p !== null && p >= config.threshold) broken.push({ id: r.id, how: `Jev ${p.toFixed(2)}`, text: r.rule });
      }
    } catch (err) {
      log({ hook: "gate", file: rel, error: String(err.message || err), code: err.code });
      if (!broken.length) {
        emit({ systemMessage: `Jev rule check skipped for ${rel}: ${err.message || err}` });
        return;
      }
    }
  } else if (jevRules.length) {
    log({ hook: "gate", file: rel, skipped: "no key", rules: jevRules.map((r) => r.id) });
  }

  if (!broken.length) return;
  log({ hook: "gate", file: rel, decision: "deny", rules: broken.map((b) => b.id) });
  emit({
    hookSpecificOutput: {
      hookEventName: "PreToolUse",
      permissionDecision: "deny",
      permissionDecisionReason:
        `After Sunday rule check blocked this edit to ${rel}:\n` +
        broken.map((b) => `- [${b.id}] (${b.how}) ${b.text}`).join("\n") +
        "\n\nRevise the change so it follows the rule. If you think this is a false positive, " +
        "explain why to the user and let them decide. Do not work around the check.",
    },
  });
}

main().catch((err) => {
  log({ hook: "gate", fatal: String(err?.stack || err) });
  // Fail open on bugs in this script too.
});
