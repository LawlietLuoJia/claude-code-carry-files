---
description: "List or attach an existing carry-files task, then inject its minimal HANDOFF.md context."
allowed-tools: "Bash Read"
---

Resume a carry-files task. Arguments are optional: `$ARGUMENTS`

Run this command from the current working directory:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/skills/carry-files/scripts/carry.py" resume $ARGUMENTS
```

If no task id was provided, show the candidate list and stop. If a task id was provided:

1. The printed `HANDOFF` is the only default restored context. It has 6 structured sections:
   - `## 目标与范围` — what we're building/doing
   - `## 当前位置` — where we are right now
   - `## 下一步行动` — what to do first after resumption
   - `## 阻塞与风险` — known issues
   - `## 待澄清项` — urgent unresolved questions tagged [AMBIGUITY]/[MISSING]/[CONFLICT]
   - `## 文件索引` — carry-system file navigation
2. The `INDEX` section lists file paths with descriptions. Use it as a navigation aid.
3. The `GUIDE` section tells you which file to read for what need.
4. Read `TASK.md`, `PROGRESS.md`, or `FINDINGS.md` only if the HANDOFF references them or if you need deeper context.
