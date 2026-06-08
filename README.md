# carry-files

`carry-files` is a lightweight Claude Code plugin for long-running tasks that need continuity across compacted or restarted conversations.

It is intentionally quiet:

- No context is injected on session start.
- No task is attached from `cwd` alone.
- Hooks only record and block after `/carry-start` or `/carry-resume` attaches the current Claude session.
- The only default injected task context is `HANDOFF.md` plus file paths for deeper context.

## Commands

- `/carry-start "<task name>"` creates `.carry/` in the current directory and attaches this session.
- `/carry-resume [task-id]` lists active tasks or attaches one task and prints `HANDOFF.md`.
- `/carry-checkpoint` LLM-driven: update all task files, write a Checkpoint Review in `PROGRESS.md`, then the script validates and seals `receipt.json`.
- `/carry-status` shows task state and dirty/checkpoint status.
- `/carry-pause` detaches this session so hooks stop recording or blocking.
- `/carry-close` performs a final checkpoint then closes the task.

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

## Important Notes

- Run `/carry-checkpoint` before `/clear` - the plugin cannot intercept clear.
- `HANDOFF.md` must stay under 8192 bytes; target 4KB.
- The checkpoint script validates a `Checkpoint Review` format in `PROGRESS.md` before sealing.
