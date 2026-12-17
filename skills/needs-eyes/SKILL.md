---
name: needs-eyes
description: Reconcile your changes against safety budgets before handing back control. Use at the end of any task that changed code, before saying the work is done, and whenever the user asks whether a change is safe to ship.
---

# Needs-Eyes reconciliation

Agents should run the repetitive 90% end to end and queue the deciding
10% for a human instead of guessing. This skill is that queue.

## When to run

- Before handing back control after changing code.
- Before opening a pull request.
- When the user asks "is this safe to ship?" or similar.

## How to run

From the repository root:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/reconcile.py" --repo .
```

Use `--base origin/main` to reconcile a branch, and tune budgets with
`--max-files` / `--max-lines` only when the user sets them. Never raise
a budget yourself to make a finding disappear.

## Reading the verdict

- `WITHIN-BUDGET` (exit 0): report the counts and any notes, then hand back.
- `NEEDS-EYES` (exit 2): stop. List every finding verbatim, say which
  human decision each one needs, and wait. Do not commit, push, or
  override on your own. A possible secret means: tell the user to rotate
  it first, then remove it from the change.
- Exit 1: report the error plainly; do not claim the change was checked.

## Rules

- The report is evidence, not decoration: quote the numbers it printed.
- Missing test evidence is a note, not a pass. Attach the test command
  and its result next to the report.
- Pair well with architecture checks (for example Actual AI's ADR
  checks): those judge whether the change follows the team's decisions,
  this judges whether the change stayed inside its safety budget.
