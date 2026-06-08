---
description: "LLM-driven checkpoint: review all .carry/ files, update as needed, then seal receipt."
allowed-tools: "Read Write Edit Bash"
---

Create a carry-files checkpoint for the active task or optional task id: `$ARGUMENTS`

## Step 1: Read current state

Read all task files to understand what's already recorded:
- `.carry/PROJECT.md` and `.carry/STATE.md` (project-level)
- `.carry/tasks/<task-id>/TASK.md`, `PROGRESS.md`, `FINDINGS.md`, `HANDOFF.md` (task-level)

## Step 2: Review and update files

Based on the current conversation context and any dirty events since the last checkpoint, update each file as needed.

### File responsibilities

| File | Level | Responsibility | Typical update frequency |
|------|-------|---------------|------------------------|
| `PROJECT.md` | project | Long-term boundaries, stable rules, cross-task constraints | Rarely - usually `no-change` |
| `STATE.md` | project | Project position, active tasks, current phase | Low - only when project state shifts |
| `TASK.md` | task | Goal, scope, acceptance criteria, key decisions, task status | When decisions change or criteria are met |
| `FINDINGS.md` | task | Stable findings, failure lessons, open questions, risks | When new discoveries or failures occur |
| `PROGRESS.md` | task | Timeline of what was done, verification results | Usually updated - session summary and Checkpoint Review |
| `HANDOFF.md` | task | Only context needed to resume work (<=8192 bytes) | Always reviewed; update only when resume context changes |

### Update rules

- **HANDOFF.md**: Review this file every checkpoint. Update it only when the resume-critical context has changed: goal, current state, next step, blockers, or decisions that would cause rework if forgotten. Do NOT include full logs, ordinary process, or "important but not needed to continue" content. Target <=4KB, hard limit 8192 bytes.
- **Reference existing artifacts**: Do not copy PRDs, plans, ADRs, issues, commits, diffs, design docs, or other formal artifacts into `HANDOFF.md`. Reference them by file path instead. If a conclusion is resume-critical, summarize it in one sentence with the path for full detail.
- **Redact sensitive information**: Do not record API keys, tokens, passwords, authorization headers, or personal information in any carry file. Write `<redacted>` if the fact is important but the value is sensitive.
- **Cross-file consistency**: Before finalizing, verify that `TASK.md`, `FINDINGS.md`, and `HANDOFF.md` do not contradict each other on goal, current status, next step, or blockers.
- **TASK.md**: Update Current Status (phase), mark completed acceptance criteria `[x]`, add Key Decisions with reasons.
- **FINDINGS.md**: Promote confirmed discoveries, add failure lessons, update Open Questions (add new, remove resolved).
- **PROGRESS.md**: Append a human-readable session summary and Checkpoint Review. If no meaningful work happened, record a concise no-op review instead of inventing changes.
- **PROJECT.md** and **STATE.md**: Only update if project boundaries, rules, or active task list changed. Usually `no-change`.

### Step 3: Write Checkpoint Review

After updating files, append a Checkpoint Review block to `PROGRESS.md` using this exact format:

```markdown
## Checkpoint Review
- PROJECT.md: {updated|no-change} - {reason}
- STATE.md: {updated|no-change} - {reason}
- TASK.md: {updated|no-change} - {reason}
- FINDINGS.md: {updated|no-change} - {reason}
- PROGRESS.md: {updated|no-change} - {reason}
- HANDOFF.md: {updated|no-change} - {reason}
```

Each line must be present. Status must be exactly `updated` or `no-change`. The reason should be a short phrase.

### Step 4: Seal the checkpoint

Run the verification script:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/skills/carry-files/scripts/carry.py" checkpoint $ARGUMENTS
```

If verification fails, fix the reported issue and rerun. Do not claim the checkpoint is complete until the script says it was sealed.
