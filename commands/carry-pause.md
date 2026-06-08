---
description: "Detach carry-files from the current project/session so hooks stop recording or blocking."
allowed-tools: "Bash"
---

Pause carry-files for the current project/session.

Run:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/skills/carry-files/scripts/carry.py" pause
```

Report that carry-files will no longer record or block until `/carry-start` or `/carry-resume` is run again.
