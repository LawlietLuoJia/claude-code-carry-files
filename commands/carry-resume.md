---
description: "List or attach an existing carry-files task, then inject its minimal HANDOFF.md context."
allowed-tools: "Bash"
---

Resume a carry-files task. Arguments are optional: `$ARGUMENTS`

Run this command from the current working directory:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/skills/carry-files/scripts/carry.py" resume $ARGUMENTS
```

If no task id was provided, show the candidate list and stop. If a task id was provided, treat the printed `HANDOFF` and `INDEX` as the only default restored context. Read `TASK.md`, `PROGRESS.md`, or `FINDINGS.md` only if needed.
