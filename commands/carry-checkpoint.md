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
| `PROJECT.md` | project | 项目边界、导航图、稳定规则、跨任务约束 | Rarely - usually `no-change` |
| `STATE.md` | project | 项目位置、活跃任务、当前阶段 | Low - only when project state shifts |
| `TASK.md` | task | 目标、范围、验收标准、关键决策、任务状态 | When decisions change or criteria are met |
| `FINDINGS.md` | task | 已确认的知识、失败教训、持久性待决问题、风险 | When new discoveries or failures occur |
| `PROGRESS.md` | task | 时间线工作记录、验证结果 | Usually updated - session summary and Checkpoint Review |
| `HANDOFF.md` | task | 恢复会话所需的唯一上下文（<=8192 bytes） | Always reviewed; update only when resume context changes |

### Update rules

- **HANDOFF.md**: Review this file every checkpoint. It has 6 structured sections:
  - `## 目标与范围` — stable, rarely changes between checkpoints
  - `## 当前位置` — update every checkpoint with latest progress
  - `## 下一步行动` — concrete, actionable next step with specific references
  - `## 阻塞与风险` — known blockers and risks
  - `## 待澄清项` — urgent blocking issues for immediate resolution (short-lived). Tag as `[AMBIGUITY]`, `[MISSING]`, or `[CONFLICT]`. When resolved, remove from here. When persistent, escalate to FINDINGS.md Open Questions.
  - `## 文件索引` — carry-system file navigation (usually no-change)
  - Target <=4KB, hard limit 8192 bytes. Do NOT include full logs, raw data, or detail recoverable from other files.
- **Reference existing artifacts**: Do not copy PRDs, plans, ADRs, issues, commits, diffs, design docs, or other formal artifacts into `HANDOFF.md`. Reference them by file path instead. If a conclusion is resume-critical, summarize it in one sentence with the path for full detail.
- **Redact sensitive information**: Do not record API keys, tokens, passwords, authorization headers, or personal information in any carry file. Write `<redacted>` if the fact is important but the value is sensitive.
- **Cross-file consistency**: Before finalizing, verify that `TASK.md`, `FINDINGS.md`, and `HANDOFF.md` do not contradict each other on goal, current status, next step, or blockers.
- **TASK.md**: Update Current Status (phase), mark completed acceptance criteria `[x]`, add Key Decisions with reasons.
- **FINDINGS.md**: Promote confirmed discoveries, add failure lessons, update Open Questions (add new, remove resolved). Open Questions are for **persistent, structural** unresolved issues — not urgent blocking items (those go in HANDOFF.md 待澄清项).
- **PROGRESS.md**: Append a human-readable session summary and Checkpoint Review. If no meaningful work happened, record a concise no-op review instead of inventing changes.
- **PROJECT.md** and **STATE.md**: Only update if project boundaries, rules, or active task list changed. Usually `no-change`.

### Clarification item lifecycle

HANDOFF 待澄清项 and FINDINGS.md Open Questions have distinct roles:
- **HANDOFF 待澄清项** = urgent, blocking the current session (short-lived). Remove when resolved.
- **FINDINGS.md Open Questions** = persistent, structural unknowns (long-lived). Add when a 待澄清项 persists across checkpoints.
- **Checkpoint Review** tracks the flow: resolved → removed from HANDOFF; unresolved → escalated to FINDINGS.md.

## Step 3: Write Checkpoint Review

After updating files, append a Checkpoint Review block to `PROGRESS.md` using this format:

```markdown
## Checkpoint Review
### 文件更新状态
- PROJECT.md: {updated|no-change} - {reason}
- STATE.md: {updated|no-change} - {reason}
- TASK.md: {updated|no-change} - {reason}
- FINDINGS.md: {updated|no-change} - {reason}
- PROGRESS.md: {updated|no-change} - {reason}
- HANDOFF.md: {updated|no-change} - {reason} (NNN bytes)

### 上下文质量自检
- [ ] HANDOFF 聚焦：目标 <4KB，未包含过多细节
- [ ] 待澄清项已处理：紧急项已解决或已升级到 FINDINGS.md
- [ ] 无上下文缺失：HANDOFF 包含了恢复工作所需的关键信息
- [ ] 无上下文泛滥：HANDOFF 不包含大量原始数据或可从其他文件恢复的细节

### 待澄清项状态
- [AMBIGUITY] {description} → 已解决（原因）| 仍待澄清 | 已升级到 FINDINGS.md
- [MISSING] {description} → 已补充 | 仍缺失 | 已升级到 FINDINGS.md
- [CONFLICT] {description} → 已确认 | 仍冲突 | 已升级到 FINDINGS.md
```

Each file line must be present under `### 文件更新状态`. Status must be exactly `updated` or `no-change`. The `### 上下文质量自检` and `### 待澄清项状态` sections must exist (checkbox content is not validated by script). If no 待澄清项 exist, write `- None.` under 待澄清项状态.

## Step 4: Seal the checkpoint

Run the verification script:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/skills/carry-files/scripts/carry.py" checkpoint $ARGUMENTS
```

If verification fails, fix the reported issue and rerun. Do not claim the checkpoint is complete until the script says it was sealed.
