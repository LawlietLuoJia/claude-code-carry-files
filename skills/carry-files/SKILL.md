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
  version: "0.1.0"
---

# carry-files

Use this workflow only when the user explicitly invokes a `carry-*` command.

The plugin keeps persistent task context in `.carry/` and avoids automatic context injection. A task affects hooks only after this Claude session is attached by `/carry-start` or `/carry-resume`.

## Principles

- Do not auto-attach from `cwd`.
- Do not inject task context on `SessionStart`.
- Use `HANDOFF.md` as the only default resume context.
- Read `TASK.md`, `PROGRESS.md`, and `FINDINGS.md` only when deeper context is needed.
- Run `/carry-checkpoint` before stopping or compacting after meaningful writes or important shell commands.

## Files

- `.carry/registry.json`
- `.carry/PROJECT.md`
- `.carry/STATE.md`
- `.carry/tasks/<task-id>/TASK.md`
- `.carry/tasks/<task-id>/PROGRESS.md`
- `.carry/tasks/<task-id>/FINDINGS.md`
- `.carry/tasks/<task-id>/HANDOFF.md`
- `.carry/tasks/<task-id>/events.jsonl`
- `.carry/tasks/<task-id>/receipt.json`

## Checkpoint Rule

`/carry-checkpoint` must update the Markdown task files and then seal a receipt. If the receipt does not cover the latest event sequence, `Stop` and `PreCompact` hooks continue to block.
