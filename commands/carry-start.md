---
description: "Start a carry-files long-task context and attach this Claude session."
allowed-tools: "Bash"
---

Start a new explicit carry-files task for: `$ARGUMENTS`

Run this command from the current working directory:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/skills/carry-files/scripts/carry.py" start "$ARGUMENTS"
```

After the command finishes, report the created task id and remind the user that only this explicitly attached session will be recorded or blocked.
