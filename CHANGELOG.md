# Changelog

## [0.4.2] - 2026-06-12

### Behavioral Optimization

Based on comprehensive behavioral testing (3 independent subagent tests + static analysis), identified and addressed the weakest link in HANDOFF's document guidance mechanism.

### Changed
- **HANDOFF 文件索引 `(已更新)` 标记约定**: checkpoint 时更新的文件在索引中追加 `(已更新)` 标签，让恢复者优先读取有新内容的文件（解决隐式需求不可靠问题）
- **PROGRESS.md 长任务精简提示**: 模板增加注释提醒 checkpoint 时精简旧记录，防止长任务膨胀

## [0.4.1] - 2026-06-12

### SKILL.md Quality Optimization (darwin-skill 87.6→89.6)

### Changed
- Added Checkpoint Review filled example and TASK.md template skeleton (dim8)
- Added Python 3.10+ and multi-session failure modes (dim3)
- Added scripts directory listing with Python dependency (dim6)

## [0.4.0] - 2026-06-11

### Context Engineering Architecture Merge

Inspired by [addyosmani/agent-skills context-engineering](https://github.com/addyosmani/agent-skills/tree/main/skills/context-engineering), integrated structured context hierarchy and quality management into carry-files templates and validation — without changing the core hook/receipt mechanism.

### Changed
- **HANDOFF.md restructured** from free-form narrative to 6 structured sections: 目标与范围, 当前位置, 下一步行动, 阻塞与风险, 待澄清项, 文件索引. Neutral language (domain-agnostic, not coding-specific).
- **PROJECT.md enhanced** with 项目导航图 section for project-level navigation by domain/module areas.
- **Checkpoint Review expanded** with two new sections: `### 上下文质量自检` (quality self-check) and `### 待澄清项状态` (clarification item lifecycle tracking).
- **validate_checkpoint_review()** now supports dual-path validation: new format (with quality sections) and old format (backward compatible). v0.5.0 will require new format only.
- **ctx-meta auto-injection**: `command_checkpoint()` automatically injects/updates `<!-- ctx-meta: {"ver":2,"bytes":NNN,"budget":8192} -->` into HANDOFF.md header. Managed by script, not LLM.
- **FILE_INDEX_DESCRIPTIONS** and **GUIDE_TEXT** updated to reflect new HANDOFF structure and clarification/FINDINGS relationship.
- **carry-start.md** now guides LLM to fill initial context and PROJECT.md navigation map.
- **carry-resume.md** now documents the 6 HANDOFF sections for quick orientation.
- **carry-checkpoint.md** completely rewritten with quality self-check, clarification lifecycle rules, and new review format.

### Clarification Item Lifecycle
- HANDOFF `待澄清项` = urgent blocking issues (short-lived, tagged [AMBIGUITY]/[MISSING]/[CONFLICT])
- FINDINGS.md `Open Questions` = persistent structural unknowns (long-lived)
- Checkpoint Review tracks flow: resolved → removed from HANDOFF; persistent → escalated to FINDINGS.md

### Not Changed
- Core hook mechanism (SessionStart, PostToolUse, Stop, PreCompact) unchanged
- Receipt verification with SHA256 hashes unchanged
- Dirty state tracking and deadlock protection unchanged
- 8KB HANDOFF hard limit and 4KB soft target unchanged

## [0.3.0] - 2026-06-10

### Fixed
- **Compact auto-injection now works correctly.** Previous implementation tried to inject `HANDOFF.md` via PreCompact hook's stdout — this does not work because Claude Code does not inject PreCompact stdout as context.
- Moved injection to SessionStart hook using the correct `hookSpecificOutput.additionalContext` JSON mechanism.

### Changed
- `hook_session_start()`: rewritten to inject `HANDOFF.md` only when `source="compact"` (post-compact session start). Does not inject on `startup`, `resume`, or `clear`.
- `hook_pre_compact()`: removed `print_resume_payload()` calls. Retains dirty state blocking and deadlock protection.
- New helper `build_handoff_context()` extracts HANDOFF content for JSON injection.
- `print_resume_payload()` still used by `/carry-start` and `/carry-resume` commands (unchanged).

### Added
- Compact auto-injection: after `/compact`, `HANDOFF.md` is automatically restored to context.
- File index appended to injection for quick reference to task files.

## [0.2.1] - 2026-06-09

### Added
- Prompt-level dedup for checkpoint reviews.
- Redaction rules for sensitive content.
- Consistency rules for carry-checkpoint command.

## [0.1.0] - 2026-06-08

### Added
- Initial release.
- Core commands: `/carry-start`, `/carry-resume`, `/carry-checkpoint`, `/carry-status`, `/carry-pause`, `/carry-close`.
- Hooks: SessionStart, PostToolUse, Stop, PreCompact.
- Task persistence in `.carry/` directory.
- Dirty state detection with SHA256 receipt verification.
- Deadlock protection for PreCompact blocking.
