---
description: "Close a carry-files task and remove it from resume candidates."
allowed-tools: "Bash"
---

Close the active carry-files task or optional task id: `$ARGUMENTS`

First ensure the task is checkpointed. Then run:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/skills/carry-files/scripts/carry.py" close $ARGUMENTS
```

If the script says the task is dirty, run `/carry-checkpoint` first unless the user explicitly wants to force-close from the script.
