---
name: carry-files
description: Lightweight explicit carry-over files for long tasks. Use when the user wants to persist work across sessions, save progress before /compact, resume interrupted tasks, or prevent data loss. Trigger words: 跨session, 持久化, 保存进度, 恢复任务, checkpoint. Commands: /carry-start, /carry-resume, /carry-checkpoint, /carry-status, /carry-pause, /carry-close. Silent unless session is explicitly attached.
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

Use this workflow only when the user explicitly invokes a `carry-*` command. Silent unless session is explicitly attached via `/carry-start` or `/carry-resume`.

## Workflow

```
/carry-start → attach → work → 🔴 /carry-checkpoint → work more → 🔴 /carry-checkpoint → /carry-close
                                      ↑                                           |
                                      +───── Stop/PreCompact blocks if dirty ──────+

/carry-status [task-id]  →  inspect state  |  /carry-pause  →  detach hooks (no recording/blocking)
```

1. **Start**: `/carry-start <description>` → creates `.carry/` structure, attaches session. Populate `TASK.md` with: goal (1 sentence), scope (bullet list), acceptance criteria (checklist), status: active.
2. **Work**: PostToolUse hook records dirty events on file writes
3. 🔴 **Checkpoint**: `/carry-checkpoint` → review all 6 files, script validates and seals receipt
4. **Stop/Compact**: hooks check dirty state → clean = allow, dirty = block until checkpointed
5. **Resume**: `/carry-resume <task-id>` → injects HANDOFF + INDEX with file descriptions. If user does not provide task-id, run `/carry-status` first to list active tasks from `registry.json`.
6. **Status**: `/carry-status [task-id]` → shows task phase, dirty state, last checkpoint time
7. **Pause**: `/carry-pause` → detaches session, hooks stop recording and blocking until next `/carry-start` or `/carry-resume`
8. **Close**: `/carry-close` → marks task completed, removes hook bindings

🔴 **`/clear` cannot be intercepted** — always run `/carry-checkpoint` before clearing.

## Navigation Guide

After resume/compact, read files based on what you need:

| Need | File |
|------|------|
| Goal, scope, acceptance criteria | `TASK.md` |
| Work history, verification results | `PROGRESS.md` |
| Findings, failure lessons, risks | `FINDINGS.md` |
| Current state, next step, blockers | `HANDOFF.md` (default injected) |

Provide file path links when referencing carry-files content. Read the corresponding file when the user asks for detail or when resuming a complex task.

## Principles

- Do not auto-attach from `cwd`.
- Inject `HANDOFF.md` + INDEX + GUIDE on `SessionStart` only after `/compact` (source=`compact`). Do not inject on startup, resume, or clear.
- `/carry-resume`: LLM reads HANDOFF.md explicitly via Read tool (not auto-injected).
- Use `HANDOFF.md` as the only default resume context (<=8192 bytes).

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

Script validates before sealing. Missing entries or invalid statuses → checkpoint failure.

## Failure Modes

| Scenario | Response |
|----------|----------|
| 🔴 HANDOFF > 8192 bytes | Trim to ≤4KB target. Priority: keep current state + next step + blockers → delete completed work history → compress decision rationale. Re-run checkpoint. |
| 🔴 Missing/invalid Checkpoint Review | Script rejects. All 6 files need `updated`/`no-change` + reason |
| 🔴 Stop blocked (dirty state) | Run `/carry-checkpoint`, then stop again |
| 🔴 PreCompact blocked | Run `/carry-checkpoint`, then compact. 2nd block = deadlock protection (auto-allow) |
| 🔴 `/clear` without checkpoint | Context lost. Cannot intercept. |

## Anti-Patterns

- ❌ Copy PRDs/plans/diffs into HANDOFF.md → reference by file path
- ❌ Record API keys/tokens/passwords → use `<redacted>`
- ❌ Skip Checkpoint Review → script requires all 6 files listed
- ❌ Invent changes when nothing happened → write concise no-op review
- ❌ Auto-attach sessions → only via `/carry-start` or `/carry-resume`
