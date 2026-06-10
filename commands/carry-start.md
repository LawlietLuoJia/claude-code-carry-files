---
description: "Start a carry-files long-task context and attach this Claude session."
allowed-tools: "Read Write Edit Bash"
---

Start a new explicit carry-files task for: `$ARGUMENTS`

Run this command from the current working directory:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/skills/carry-files/scripts/carry.py" start "$ARGUMENTS"
```

After the command finishes:

1. Report the created task id.
2. **Populate initial context**: Based on the task description, fill in the newly created files:
   - `TASK.md` — define concrete goal, scope (in/out), and measurable acceptance criteria from `$ARGUMENTS`
   - `HANDOFF.md` — the `## 目标与范围` and `## 下一步行动` sections should reflect the concrete task
   - `PROJECT.md` — if this is the first task in this directory, add relevant areas to `## 项目导航图` section (e.g., key resources, domain areas, reference materials)
3. Remind the user that only this explicitly attached session will be recorded or blocked.
