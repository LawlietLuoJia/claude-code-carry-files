# carry-files

`carry-files` is a lightweight Claude Code plugin for long-running tasks that need continuity across compacted or restarted conversations. It works for any project type — coding, documentation, research, course development, etc.

It is intentionally quiet:

- No task is attached from `cwd` alone.
- Hooks only record and block after `/carry-start` or `/carry-resume` attaches the current Claude session.
- **After `/compact`**, `HANDOFF.md` is automatically injected via the SessionStart hook — no manual resume needed.
- On new sessions (`/startup`, `/resume`, `/clear`), no context is injected — use `/carry-resume` to attach manually.

## Commands

- `/carry-start "<task name>"` creates `.carry/` in the current directory and attaches this session. Fills initial TASK.md and PROJECT.md navigation map.
- `/carry-resume [task-id]` lists active tasks or attaches one task and prints `HANDOFF.md` (6 structured sections).
- `/carry-checkpoint` LLM-driven: update all task files, write a structured Checkpoint Review (file status + quality self-check + clarification tracking) in `PROGRESS.md`, then the script validates and seals `receipt.json`.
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
- `registry.json` - task registry
- `PROJECT.md` - 项目边界、项目导航图（按领域/模块组织）、稳定规则、跨任务约束
- `STATE.md` - project position, active tasks

**Task-level (under `tasks/<date>-<slug>/`):**
- `TASK.md` - goal, scope, acceptance criteria, decisions
- `PROGRESS.md` - timeline, checkpoint reviews (with quality self-check)
- `FINDINGS.md` - confirmed knowledge, failure lessons, persistent open questions, risks
- `HANDOFF.md` - **only default injected context** (<=8192 bytes, target <=4KB). Structured as:
  - `## 目标与范围` — task essence (stable)
  - `## 当前位置` — progress snapshot (updated every checkpoint)
  - `## 下一步行动` — concrete next action
  - `## 阻塞与风险` — blockers and risks
  - `## 待澄清项` — urgent blocking questions [AMBIGUITY]/[MISSING]/[CONFLICT]
  - `## 文件索引` — carry-system file navigation
- `events.jsonl` - raw event log
- `receipt.json` - checkpoint seal with SHA256 file hashes and ctx-meta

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
- The checkpoint script validates a structured Checkpoint Review format in `PROGRESS.md` before sealing.
- HANDOFF 待澄清项 are for **urgent blocking items** — resolved ones should be removed; persistent ones escalated to FINDINGS.md Open Questions.
