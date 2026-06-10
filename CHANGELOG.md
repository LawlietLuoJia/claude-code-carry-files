# Changelog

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
