# carry-files

`carry-files` is a lightweight Claude Code plugin for long-running tasks that need continuity across compacted or restarted conversations.

It is intentionally quiet:

- No task is attached from `cwd` alone.
- Hooks only record and block after `/carry-start` or `/carry-resume` attaches the current Claude session.
- **After `/compact`**, `HANDOFF.md` is automatically injected via the SessionStart hook — no manual resume needed.
- On new sessions (`/startup`, `/resume`, `/clear`), no context is injected — use `/carry-resume` to attach manually.

## Commands

- `/carry-start "<task name>"` creates `.carry/` in the current directory and attaches this session.
- `/carry-resume [task-id]` lists active tasks or attaches one task and prints `HANDOFF.md`.
- `/carry-checkpoint` LLM-driven: update all task files, write a Checkpoint Review in `PROGRESS.md`, then the script validates and seals `receipt.json`.
- `/carry-status` shows task state and dirty/checkpoint status.
- `/carry-pause` detaches this session so hooks stop recording or blocking.
- `/carry-close` performs a final checkpoint then closes the task.

## Compact Auto-Injection

When you run `/compact`, the plugin automatically injects `HANDOFF.md` into the post-compact context via the SessionStart hook's `hookSpecificOutput.additionalContext` mechanism:

1. Claude Code fires `SessionStart` with `source="compact"`
2. The hook checks for an attached carry task
3. If found, it reads `HANDOFF.md` and injects it as additional context
4. You see your task context restored without any manual action

**Dirty state protection**: If you have uncheckpointed changes, PreCompact blocks the first compact attempt and warns you. A second attempt is allowed (deadlock protection) — but the injected HANDOFF may be stale. Always `/carry-checkpoint` before compacting.

## Files

Project data lives under `.carry/`:

**Project-level:**
- `registry.json`
- `PROJECT.md` - long-term boundaries, stable rules
- `STATE.md` - project position, active tasks

**Task-level (under `tasks/<date>-<slug>/`):**
- `TASK.md` - goal, scope, acceptance criteria, decisions
- `PROGRESS.md` - timeline, checkpoint reviews
- `FINDINGS.md` - findings, lessons, open questions
- `HANDOFF.md` - **only default injected context** (<=8192 bytes)
- `events.jsonl` - raw event log
- `receipt.json` - checkpoint seal

## Hooks

| Hook | Purpose |
|------|---------|
| `SessionStart` | Inject `HANDOFF.md` after `/compact` only |
| `PostToolUse` | Record file edits/bash commands as events |
| `Stop` | Block exit if task has uncheckpointed dirty state |
| `PreCompact` | Block compact if dirty; deadlock protection on 2nd attempt |

## Important Notes

- Run `/carry-checkpoint` before `/clear` - the plugin cannot intercept clear.
- `HANDOFF.md` must stay under 8192 bytes; target 4KB.
- The checkpoint script validates a `Checkpoint Review` format in `PROGRESS.md` before sealing.
