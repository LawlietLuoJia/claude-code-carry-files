# carry-files — Claude Code 任务持久化插件

[English](README.md)

一个 [Claude Code](https://docs.anthropic.com/en/docs/claude-code) 插件，将长任务的运行状态保存到文件中，防止上下文压缩或会话重启时丢失进度。

## 背景

Claude Code 有上下文窗口限制。窗口填满后，对话会被压缩（"compact"）——较早的消息被摘要以腾出空间。已经做过什么、发现了什么、下一步是什么，这些重要细节可能在压缩中丢失。

如果关闭并重新打开会话，所有上下文全部消失。

短任务可以忍受。长任务——数小时的调试、数天的功能开发——丢失上下文意味着丢失数小时的工作。你必须重新解释问题、重新发现已经尝试过的方案、重建停在了哪里。

## carry-files 如何工作

carry-files 将任务状态保存到项目中的 `.carry/` 目录。上下文压缩时，自动将摘要注回对话。休息后恢复时，一条命令还原状态。

### 生命周期

```
/carry-start "修复登录流程的认证 bug"
    ↓
.工作数小时...
    ↓
/carry-checkpoint        ← 保存当前状态
    ↓
.继续工作...
    ↓
/上下文压缩/             ← HANDOFF 自动注入（你继续工作）
    ↓
/继续工作...
    ↓
/carry-checkpoint
    ↓
/carry-close             ← 归档任务
```

如果完全关闭了会话：

```
/新会话开始
    ↓
/carry-resume            ← 注入 HANDOFF，从上次中断处继续
```

### 保存了什么

```
.carry/
├── PROJECT.md          # 项目级上下文（很少变化）
├── HANDOFF.md          # ≤8KB — 恢复时注入的摘要
└── tasks/<task-id>/
    ├── TASK.md         # 目标、范围、验收标准、关键决策
    ├── STATE.md        # 当前状态、下一步、阻塞项
    ├── FINDINGS.md     # 已发现的内容、待解决问题
    ├── PROGRESS.md     # 检查点历史，含逐文件变更记录
    └── receipt.json    # 检查点时所有文件的 SHA256 哈希封存
```

### 检查点：状态如何保存

运行 `/carry-checkpoint` 时，发生两件事：

1. **LLM 审视对话**，判断 6 个文件中哪些需要更新。在 PROGRESS.md 中写入 Checkpoint Review——一个结构化记录，每个文件标记为 `updated` 或 `no-change` 并附理由。

2. **Python 脚本验证 review 格式**（正则检查 6 个文件是否都被处理了），然后创建包含所有任务文件 SHA256 哈希的 `receipt.json`。

验证这一步很关键：它捕获 LLM 跳过文件或写出格式错误的 review 的情况。没有验证，检查点可能静默遗漏重要状态。

### Hook：防止意外数据丢失

carry-files 注册四个 hook：

| Hook | 做什么 |
|------|--------|
| **SessionStart** | `/compact` 后自动注入 `HANDOFF.md`（通过 `hookSpecificOutput.additionalContext`），仅在 `source="compact"` 时触发。新会话、resume、clear 不注入。 |
| **PostToolUse** | 追踪 Write/Edit/Bash 调用，检测上次检查点后是否有状态变化 |
| **Stop** | 如果有未保存的进度（脏状态），用 exit code 2 阻塞会话退出。你必须先 checkpoint 或 pause。 |
| **PreCompact** | 如果有脏状态，阻塞压缩（exit 2），第二次尝试自动放行（死锁保护）。注入已移至 SessionStart。 |

Stop 和 PreCompact hook 使用 exit code 2，Claude Code 将其视为"阻塞"信号。这是机器强制约束——在你显式 checkpoint 或 pause 之前，会话无法关闭或压缩。

### HANDOFF.md：注入了什么

只有 HANDOFF.md（上限 8KB）会被注入到对话中。不是完整的任务文件，不是事件日志，不是 receipt。一个简洁的摘要：你在哪里、下一步是什么。

这是有意为之：注入过多上下文会浪费你正试图保存的上下文窗口。HANDOFF 给你足够的信息继续工作，完整文件在磁盘上，需要时可以读取。

## 命令

| 命令 | 说明 |
|------|------|
| `/carry-start "<目标>"` | 创建 `.carry/` 目录，初始化任务文件，绑定会话 |
| `/carry-checkpoint` | 保存当前状态：LLM 写 review，脚本验证并封存 receipt |
| `/carry-status` | 显示活动任务、脏/干净状态、文件大小、receipt 数量 |
| `/carry-pause` | 解绑会话（hook 停止阻塞，但文件保留在磁盘上） |
| `/carry-resume` | 重新绑定会话到任务，注入 HANDOFF.md |
| `/carry-close` | 最终检查点，标记任务为已关闭 |

## 安装

```bash
git clone https://github.com/LawlietLuoJia/claude-code-carry-files.git
cp -r claude-code-carry-files ~/.claude/plugins/marketplaces/carry-files/
```

替换 hook 命令中的 `<INSTALL_PATH>`：

```bash
sed -i '' 's|<INSTALL_PATH>|~/.claude/plugins/marketplaces/carry-files|g' \
  ~/.claude/plugins/marketplaces/carry-files/.claude-plugin/plugin.json \
  ~/.claude/plugins/marketplaces/carry-files/hooks/hooks.json
```

## 测试

```bash
python3 -m pytest tests/test_carry.py -v
```

13 个测试用例覆盖处理文件操作、receipt 封存和 hook 事件处理的 Python 脚本。这些脚本构成检查点可靠性的基础设施——如果它们出了问题，检查点会静默失败或 hook 停止保护。

## 系统要求

- Python 3.9+
- Claude Code CLI

## 许可证

MIT
