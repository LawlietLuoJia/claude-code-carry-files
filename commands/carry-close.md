---
description: "Close a carry-files task with a final checkpoint."
allowed-tools: "Read Write Edit Bash"
---

Close the active carry-files task or optional task id: `$ARGUMENTS`

Before closing, perform a **final checkpoint** to capture end state:

1. Update `HANDOFF.md` with the final outcome: what was achieved, any remaining risks, where deliverables are.
2. Update `TASK.md` acceptance criteria - mark all completed items `[x]`, note any that were dropped and why.
3. Update `FINDINGS.md` with any final lessons or open questions.
4. Write a final `Checkpoint Review` in `PROGRESS.md` per the standard format.
5. Run the checkpoint script:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/skills/carry-files/scripts/carry.py" checkpoint $ARGUMENTS
```

Only after the checkpoint is sealed, run close:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/skills/carry-files/scripts/carry.py" close $ARGUMENTS
```

If the close script says the task is dirty, run `/carry-checkpoint` first. Use `--force` only if the user explicitly requests it.
