---
description: "Update carry-files checkpoint files and seal receipt.json so Stop/PreCompact can proceed."
allowed-tools: "Read Write Edit Bash"
---

Create a carry-files checkpoint for the active task or the optional task id: `$ARGUMENTS`

Before sealing, keep `HANDOFF.md` minimal and useful:

- Goal
- Current state
- Next step
- Blockers
- Key decisions only if needed for continuation

Do not copy full logs into `HANDOFF.md`. Keep it under 8192 bytes.

Then run:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/skills/carry-files/scripts/carry.py" checkpoint $ARGUMENTS
```

If the script reports verification failure, fix the reported issue and rerun the command. Do not claim the checkpoint is complete until the script says it was sealed.
