# Needs-Eyes

**Agent change reconciliation with safety budgets.**

Coding agents are great at the repetitive 90%. The deciding 10% should
go to a human, not to a guess. Needs-Eyes is a small Claude Code plugin
that reconciles what an agent actually changed against hard budgets
before it hands back control, and queues anything risky for human eyes.

It is the same pattern I run in production agent systems: safety
budgets, hard caps, and a needs-eyes queue instead of silent overrides.
It pairs naturally with architecture governance tools such as
[Actual AI](https://actual.ai/cli), whose plugin checks plans and
changes against a team's Architecture Decision Records. Actual judges
whether the change follows your decisions. Needs-Eyes judges whether
the change stayed inside its budget.

## What it checks

- **File budget** (default 20 files) and **line budget** (default 800 lines)
- **Risky paths**: `.env`, secrets/credentials, private keys, database
  migrations, payments/billing, CI workflows, deployment config
- **Possible secrets** in added lines (cloud keys, tokens, private key
  blocks, hardcoded passwords)
- **Test evidence**: source files changed with no test file in the change

Local-first: Python 3 standard library only, reads `git` output, no
network, no account, nothing leaves the machine.

## Install (Claude Code)

```text
/plugin marketplace add <owner>/needs-eyes
/plugin install needs-eyes@needs-eyes-marketplace
/reload-plugins
```

Then ask your agent to reconcile before handoff, or run:

```text
/needs-eyes:reconcile
```

## Run it without Claude Code

```bash
python3 scripts/reconcile.py --repo .                 # working tree vs HEAD
python3 scripts/reconcile.py --repo . --base origin/main
python3 scripts/reconcile.py --repo . --max-files 10 --max-lines 400 --json
```

Exit codes: `0` within budget, `2` needs eyes, `1` error. That makes it
a one-line CI gate too.

## Example output

```markdown
# Needs-Eyes reconciliation: NEEDS-EYES

- Files changed: 3
- Lines: +212 / -40

## Findings
- [needs-eyes] Risky path touched (database migration): db/migrations/0042.sql
- [note] 2 source file(s) changed with no test file in the same change.
```

## Tests

```bash
python3 -m pytest tests/ -q
```

## Author

Malik Muhammad Saad Shafiq, agentic AI engineer (NeuraFinity).
Built from production patterns: AI employees with safety budgets,
hard caps, and a needs-eyes queue.

## License

MIT
