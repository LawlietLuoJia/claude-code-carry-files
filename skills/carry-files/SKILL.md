---
name: carry-files
description: Lightweight explicit carry-over files for long Claude Code tasks. Use only when the user invokes /carry-start, /carry-resume, /carry-checkpoint, /carry-status, /carry-pause, or /carry-close. Default behavior is silent unless the current session has been explicitly attached.
user-invocable: true
allowed-tools: "Read Write Edit MultiEdit Bash Glob Grep"
hooks:
  SessionStart:
    - hooks:
        - type: command
          command: "python3 \"${CLAUDE_SKILL_DIR}/scripts/hook.py\" session-start"
  PostToolUse:
    - matcher: "Write|Edit|MultiEdit|Bash"
      hooks:
        - type: command
          command: "python3 \"${CLAUDE_SKILL_DIR}/scripts/hook.py\" post-tool-use"
  Stop:
    - hooks:
        - type: command
          command: "python3 \"${CLAUDE_SKILL_DIR}/scripts/hook.py\" stop"
  PreCompact:
    - matcher: "*"
      hooks:
        - type: command
          command: "python3 \"${CLAUDE_SKILL_DIR}/scripts/hook.py\" pre-compact"
metadata:
  version: "0.3.0"
---

# carry-files

Use this workflow only when the user explicitly invokes a `carry-*` command.

The plugin keeps persistent task context in `.carry/` and avoids automatic context injection. A task affects hooks only after this Claude session is attached by `/carry-start` or `/carry-resume`.

## Principles

- Do not auto-attach from `cwd`.
- Inject `HANDOFF.md` on `SessionStart` only after `/compact` (source=`compact`). Do not inject on startup, resume, or clear.
- Use `HANDOFF.md` as the only default resume context (<=8192 bytes).
- Read `TASK.md`, `PROGRESS.md`, and `FINDINGS.md` only when deeper context is needed.
- Run `/carry-checkpoint` before stopping, compacting, or clearing after meaningful work.
- `/clear` cannot be intercepted - always run `/carry-checkpoint` before clearing.

## Files

### Project-level (`.carry/`)

- `registry.json` - task registry (active/closed tasks, schema version).
- `PROJECT.md` - project boundaries, stable rules, cross-task constraints.
- `STATE.md` - current project position, active tasks, current phase.

### Task-level (`.carry/tasks/<task-id>/`)

- `TASK.md` - task goal, scope, acceptance criteria, key decisions, status.
- `PROGRESS.md` - timeline of work done, verification results, checkpoint reviews.
- `FINDINGS.md` - stable findings, failure lessons, open questions, risks.
- `HANDOFF.md` - **only default injected context** on resume (<=8192 bytes, target <=4KB).
- `events.jsonl` - raw event log (file writes, important bash commands).
- `receipt.json` - checkpoint seal with SHA256 file hashes.

## Checkpoint Review

Every `/carry-checkpoint` must produce a Checkpoint Review in `PROGRESS.md`:

```markdown
## Checkpoint Review
- PROJECT.md: {updated|no-change} - {reason}
- STATE.md: {updated|no-change} - {reason}
- TASK.md: {updated|no-change} - {reason}
- FINDINGS.md: {updated|no-change} - {reason}
- PROGRESS.md: {updated|no-change} - {reason}
- HANDOFF.md: {updated|no-change} - {reason}
```

The script validates this format before sealing the receipt. Missing entries or invalid statuses cause checkpoint failure.

## Checkpoint Rule

`/carry-checkpoint` is LLM-driven: the model updates Markdown files based on conversation context, then the script validates format, checks HANDOFF size, and seals a receipt. If the receipt does not cover the latest event sequence, `Stop` and `PreCompact` hooks continue to block.
