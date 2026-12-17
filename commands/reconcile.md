---
description: Reconcile current changes against safety budgets and report the verdict
---

Run the Needs-Eyes reconciler on this repository and report its verdict
exactly as printed, including every finding:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/reconcile.py" --repo . $ARGUMENTS
```

If the verdict is NEEDS-EYES, list the human decision each finding needs
and stop. Do not commit or push.
