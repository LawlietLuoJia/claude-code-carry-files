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
- `/carry-checkpoint` updates task files and seals a machine-verifiable `receipt.json`.
- `/carry-status` shows task state and dirty/checkpoint status.
- `/carry-pause` detaches this session so hooks stop recording or blocking.
- `/carry-close` closes the task and removes it from resume candidates.

## Files

Project data lives under `.carry/`:

- `registry.json`
- `PROJECT.md`
- `STATE.md`
- `tasks/<date>-<slug>/TASK.md`
- `tasks/<date>-<slug>/PROGRESS.md`
- `tasks/<date>-<slug>/FINDINGS.md`
- `tasks/<date>-<slug>/HANDOFF.md`
- `tasks/<date>-<slug>/events.jsonl`
- `tasks/<date>-<slug>/receipt.json`

`HANDOFF.md` must stay between 4KB and 8KB at most; the default hard limit is 8192 bytes.
