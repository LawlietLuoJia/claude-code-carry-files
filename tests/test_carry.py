import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills" / "carry-files" / "scripts" / "carry.py"

# Old format checkpoint review (backward compatibility)
REVIEW_BLOCK_OLD = """## Checkpoint Review
- PROJECT.md: no-change - project-level context unchanged
- STATE.md: no-change - project-level state unchanged
- TASK.md: no-change - task definition unchanged
- FINDINGS.md: no-change - no new stable findings
- PROGRESS.md: updated - checkpoint review recorded
- HANDOFF.md: updated - handoff remains continuation-ready
"""

# New format checkpoint review (v0.4.0)
REVIEW_BLOCK_NEW = """## Checkpoint Review
### 文件更新状态
- PROJECT.md: no-change - project-level context unchanged
- STATE.md: no-change - project-level state unchanged
- TASK.md: no-change - task definition unchanged
- FINDINGS.md: no-change - no new stable findings
- PROGRESS.md: updated - checkpoint review recorded
- HANDOFF.md: updated - handoff remains continuation-ready (512 bytes)

### 上下文质量自检
- [x] HANDOFF 聚焦：目标 <4KB，未包含过多细节
- [x] 待澄清项已处理：无紧急待澄清项
- [x] 无上下文缺失：HANDOFF 包含了恢复工作所需的关键信息
- [x] 无上下文泛滥：HANDOFF 不包含大量原始数据

### 待澄清项状态
- None.
"""

# Default to old format for existing tests, new tests explicitly choose
REVIEW_BLOCK = REVIEW_BLOCK_OLD


def run_cmd(args, cwd, input_data=None, env=None):
    full_env = os.environ.copy()
    for key in ("CLAUDE_SESSION_ID", "CLAUDE_CODE_SESSION_ID", "SESSION_ID"):
        full_env.pop(key, None)
    if env:
        full_env.update(env)
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        cwd=cwd,
        input=json.dumps(input_data) if input_data is not None else None,
        text=True,
        capture_output=True,
        env=full_env,
        check=False,
    )


def write_checkpoint_review(task_dir, block=REVIEW_BLOCK):
    progress = task_dir / "PROGRESS.md"
    with progress.open("a", encoding="utf-8") as handle:
        handle.write("\n" + block.strip() + "\n")


class CarryFilesTests(unittest.TestCase):
    def test_no_binding_is_silent(self):
        with tempfile.TemporaryDirectory() as td:
            cwd = Path(td)
            result = run_cmd(["start", "Long Task"], cwd)
            self.assertEqual(result.returncode, 0, result.stderr)
            pending = cwd / ".carry" / ".pending_attach.json"
            if pending.exists():
                pending.unlink()
            hook_input = {
                "session_id": "s1",
                "cwd": str(cwd),
                "tool_name": "Write",
                "tool_input": {"file_path": str(cwd / "x.txt")},
            }
            result = run_cmd(["hook-post-tool-use"], cwd, hook_input)
            self.assertEqual(result.stdout.strip(), "")
            events = list((cwd / ".carry" / "tasks").glob("*/events.jsonl"))[0]
            self.assertEqual(events.read_text(), "")
            stop = run_cmd(["hook-stop"], cwd, {"session_id": "s1", "cwd": str(cwd)})
            self.assertEqual(stop.stdout.strip(), "")

    def test_pending_attach_then_dirty_blocks_until_checkpoint(self):
        with tempfile.TemporaryDirectory() as td:
            cwd = Path(td)
            start = run_cmd(["start", "Long Task"], cwd)
            self.assertEqual(start.returncode, 0, start.stderr)
            start_hook = {
                "session_id": "s1",
                "cwd": str(cwd),
                "tool_name": "Bash",
                "tool_input": {"command": "python3 carry.py start 'Long Task'"},
            }
            attach = run_cmd(["hook-post-tool-use"], cwd, start_hook)
            self.assertIn("session attached", attach.stdout)
            stop = run_cmd(["hook-stop"], cwd, {"session_id": "s1", "cwd": str(cwd)})
            self.assertEqual(stop.stdout.strip(), "")
            write_hook = {
                "session_id": "s1",
                "cwd": str(cwd),
                "tool_name": "Write",
                "tool_input": {"file_path": str(cwd / "x.txt")},
            }
            dirty = run_cmd(["hook-post-tool-use"], cwd, write_hook)
            self.assertIn("recorded dirty event", dirty.stdout)
            blocked = run_cmd(["hook-stop"], cwd, {"session_id": "s1", "cwd": str(cwd)})
            self.assertEqual(blocked.returncode, 2)
            self.assertIn('"decision": "block"', blocked.stdout)
            precompact = run_cmd(["hook-pre-compact"], cwd, {"session_id": "s1", "cwd": str(cwd)})
            self.assertEqual(precompact.returncode, 2)
            self.assertIn('"decision": "block"', precompact.stdout)
            task = list((cwd / ".carry" / "tasks").iterdir())[0]
            write_checkpoint_review(task)
            checkpoint = run_cmd(["checkpoint"], cwd)
            self.assertEqual(checkpoint.returncode, 0, checkpoint.stdout + checkpoint.stderr)
            clean = run_cmd(["hook-stop"], cwd, {"session_id": "s1", "cwd": str(cwd)})
            self.assertEqual(clean.stdout.strip(), "")

    def test_minor_bash_does_not_dirty(self):
        with tempfile.TemporaryDirectory() as td:
            cwd = Path(td)
            env = {"CLAUDE_SESSION_ID": "s1"}
            start = run_cmd(["start", "Long Task"], cwd, env=env)
            self.assertEqual(start.returncode, 0, start.stderr)
            hook_input = {
                "session_id": "s1",
                "cwd": str(cwd),
                "tool_name": "Bash",
                "tool_input": {"command": "ls -la"},
            }
            result = run_cmd(["hook-post-tool-use"], cwd, hook_input)
            self.assertEqual(result.stdout.strip(), "")
            events = list((cwd / ".carry" / "tasks").glob("*/events.jsonl"))[0]
            self.assertEqual(events.read_text(), "")
            stop = run_cmd(["hook-pre-compact"], cwd, {"session_id": "s1", "cwd": str(cwd)})
            # v0.3.0: PreCompact no longer injects HANDOFF (moved to SessionStart compact)
            # Clean state → exit 0, no block decision
            self.assertEqual(stop.returncode, 0)
            self.assertNotIn('"decision": "block"', stop.stdout)

    def test_handoff_limit_fails_checkpoint(self):
        with tempfile.TemporaryDirectory() as td:
            cwd = Path(td)
            env = {"CLAUDE_SESSION_ID": "s1"}
            run_cmd(["start", "Long Task"], cwd, env=env)
            task = list((cwd / ".carry" / "tasks").iterdir())[0]
            (task / "HANDOFF.md").write_text("x" * 9000)
            hook_input = {
                "session_id": "s1",
                "cwd": str(cwd),
                "tool_name": "Write",
                "tool_input": {"file_path": str(cwd / "x.txt")},
            }
            run_cmd(["hook-post-tool-use"], cwd, hook_input)
            checkpoint = run_cmd(["checkpoint"], cwd)
            self.assertNotEqual(checkpoint.returncode, 0)
            self.assertIn("HANDOFF.md", checkpoint.stdout)

    def test_checkpoint_requires_checkpoint_review(self):
        with tempfile.TemporaryDirectory() as td:
            cwd = Path(td)
            env = {"CLAUDE_SESSION_ID": "s1"}
            run_cmd(["start", "Long Task"], cwd, env=env)
            task = list((cwd / ".carry" / "tasks").iterdir())[0]
            hook_input = {
                "session_id": "s1",
                "cwd": str(cwd),
                "tool_name": "Write",
                "tool_input": {"file_path": str(cwd / "x.txt")},
            }
            run_cmd(["hook-post-tool-use"], cwd, hook_input)
            checkpoint = run_cmd(["checkpoint"], cwd)
            self.assertNotEqual(checkpoint.returncode, 0)
            self.assertIn("Checkpoint Review", checkpoint.stdout)
            self.assertTrue((task / ".dirty.json").exists())

    def test_checkpoint_rejects_invalid_review_status(self):
        with tempfile.TemporaryDirectory() as td:
            cwd = Path(td)
            env = {"CLAUDE_SESSION_ID": "s1"}
            run_cmd(["start", "Long Task"], cwd, env=env)
            task = list((cwd / ".carry" / "tasks").iterdir())[0]
            bad_review = REVIEW_BLOCK.replace("TASK.md: no-change", "TASK.md: skipped")
            write_checkpoint_review(task, bad_review)
            hook_input = {
                "session_id": "s1",
                "cwd": str(cwd),
                "tool_name": "Write",
                "tool_input": {"file_path": str(cwd / "x.txt")},
            }
            run_cmd(["hook-post-tool-use"], cwd, hook_input)
            checkpoint = run_cmd(["checkpoint"], cwd)
            self.assertNotEqual(checkpoint.returncode, 0)
            self.assertIn("TASK.md", checkpoint.stdout)
            self.assertTrue((task / ".dirty.json").exists())

    def test_checkpoint_rejects_missing_review_file(self):
        with tempfile.TemporaryDirectory() as td:
            cwd = Path(td)
            env = {"CLAUDE_SESSION_ID": "s1"}
            run_cmd(["start", "Long Task"], cwd, env=env)
            task = list((cwd / ".carry" / "tasks").iterdir())[0]
            incomplete_review = "\n".join(
                line for line in REVIEW_BLOCK.splitlines() if not line.startswith("- FINDINGS.md:")
            )
            write_checkpoint_review(task, incomplete_review)
            hook_input = {
                "session_id": "s1",
                "cwd": str(cwd),
                "tool_name": "Write",
                "tool_input": {"file_path": str(cwd / "x.txt")},
            }
            run_cmd(["hook-post-tool-use"], cwd, hook_input)
            checkpoint = run_cmd(["checkpoint"], cwd)
            self.assertNotEqual(checkpoint.returncode, 0)
            self.assertIn("FINDINGS.md", checkpoint.stdout)
            self.assertTrue((task / ".dirty.json").exists())

    def test_checkpoint_rejects_missing_review_reason(self):
        with tempfile.TemporaryDirectory() as td:
            cwd = Path(td)
            env = {"CLAUDE_SESSION_ID": "s1"}
            run_cmd(["start", "Long Task"], cwd, env=env)
            task = list((cwd / ".carry" / "tasks").iterdir())[0]
            bad_review = REVIEW_BLOCK.replace(
                "PROJECT.md: no-change - project-level context unchanged",
                "PROJECT.md: no-change",
            )
            write_checkpoint_review(task, bad_review)
            hook_input = {
                "session_id": "s1",
                "cwd": str(cwd),
                "tool_name": "Write",
                "tool_input": {"file_path": str(cwd / "x.txt")},
            }
            run_cmd(["hook-post-tool-use"], cwd, hook_input)
            checkpoint = run_cmd(["checkpoint"], cwd)
            self.assertNotEqual(checkpoint.returncode, 0)
            self.assertIn("PROJECT.md", checkpoint.stdout)
            self.assertTrue((task / ".dirty.json").exists())

    def test_checkpoint_does_not_append_recent_checkpoint_to_handoff(self):
        with tempfile.TemporaryDirectory() as td:
            cwd = Path(td)
            env = {"CLAUDE_SESSION_ID": "s1"}
            run_cmd(["start", "Long Task"], cwd, env=env)
            task = list((cwd / ".carry" / "tasks").iterdir())[0]
            write_checkpoint_review(task)
            original_handoff = (task / "HANDOFF.md").read_text(encoding="utf-8")
            hook_input = {
                "session_id": "s1",
                "cwd": str(cwd),
                "tool_name": "Write",
                "tool_input": {"file_path": str(cwd / "x.txt")},
            }
            run_cmd(["hook-post-tool-use"], cwd, hook_input)
            checkpoint = run_cmd(["checkpoint"], cwd)
            self.assertEqual(checkpoint.returncode, 0, checkpoint.stdout + checkpoint.stderr)
            next_handoff = (task / "HANDOFF.md").read_text(encoding="utf-8")
            # ctx-meta will be injected but core content preserved
            self.assertNotIn("Recent Checkpoint", next_handoff)

    def test_precompact_deadlock_protection(self):
        """PreCompact allows compaction on 2nd attempt if still dirty (deadlock protection)."""
        with tempfile.TemporaryDirectory() as td:
            cwd = Path(td)
            env = {"CLAUDE_SESSION_ID": "s1"}
            run_cmd(["start", "Long Task"], cwd, env=env)
            write_hook = {
                "session_id": "s1",
                "cwd": str(cwd),
                "tool_name": "Write",
                "tool_input": {"file_path": str(cwd / "x.txt")},
            }
            run_cmd(["hook-post-tool-use"], cwd, write_hook)
            first = run_cmd(["hook-pre-compact"], cwd, {"session_id": "s1", "cwd": str(cwd)})
            self.assertEqual(first.returncode, 2)
            second = run_cmd(["hook-pre-compact"], cwd, {"session_id": "s1", "cwd": str(cwd)})
            self.assertEqual(second.returncode, 0)

    def test_checkpoint_clears_retry_then_dirty_blocks_again(self):
        """After checkpoint clears .compact-retry, a new dirty cycle must block PreCompact again."""
        with tempfile.TemporaryDirectory() as td:
            cwd = Path(td)
            env = {"CLAUDE_SESSION_ID": "s1"}
            run_cmd(["start", "Long Task"], cwd, env=env)
            write_hook = {
                "session_id": "s1",
                "cwd": str(cwd),
                "tool_name": "Write",
                "tool_input": {"file_path": str(cwd / "x.txt")},
            }
            run_cmd(["hook-post-tool-use"], cwd, write_hook)
            block1 = run_cmd(["hook-pre-compact"], cwd, {"session_id": "s1", "cwd": str(cwd)})
            self.assertEqual(block1.returncode, 2, "First dirty cycle must block PreCompact")
            task_dirs = list((cwd / ".carry" / "tasks").iterdir())
            write_checkpoint_review(task_dirs[0])
            checkpoint = run_cmd(["checkpoint"], cwd)
            self.assertEqual(checkpoint.returncode, 0, checkpoint.stderr)
            retry_marker = task_dirs[0] / ".compact-retry"
            self.assertFalse(retry_marker.exists(), ".compact-retry must be removed by checkpoint")
            write_hook2 = {
                "session_id": "s1",
                "cwd": str(cwd),
                "tool_name": "Write",
                "tool_input": {"file_path": str(cwd / "y.txt")},
            }
            run_cmd(["hook-post-tool-use"], cwd, write_hook2)
            block2 = run_cmd(["hook-pre-compact"], cwd, {"session_id": "s1", "cwd": str(cwd)})
            self.assertEqual(block2.returncode, 2, "Second dirty cycle must also block PreCompact")

    def test_checkpoint_failure_keeps_dirty(self):
        """Checkpoint failure preserves .dirty.json so Stop keeps blocking."""
        with tempfile.TemporaryDirectory() as td:
            cwd = Path(td)
            env = {"CLAUDE_SESSION_ID": "s1"}
            run_cmd(["start", "Long Task"], cwd, env=env)
            task = list((cwd / ".carry" / "tasks").iterdir())[0]
            write_hook = {
                "session_id": "s1",
                "cwd": str(cwd),
                "tool_name": "Write",
                "tool_input": {"file_path": str(cwd / "x.txt")},
            }
            run_cmd(["hook-post-tool-use"], cwd, write_hook)
            (task / "HANDOFF.md").write_text("x" * 9000, encoding="utf-8")
            result = run_cmd(["checkpoint"], cwd)
            self.assertNotEqual(result.returncode, 0, "Checkpoint must fail on oversized HANDOFF")
            self.assertTrue((task / ".dirty.json").exists(), ".dirty.json must survive failed checkpoint")
            stop = run_cmd(["hook-stop"], cwd, {"session_id": "s1", "cwd": str(cwd)})
            self.assertEqual(stop.returncode, 2, "Stop must still block after failed checkpoint")
            pc = run_cmd(["hook-pre-compact"], cwd, {"session_id": "s1", "cwd": str(cwd)})
            self.assertEqual(pc.returncode, 2, "PreCompact must still block after failed checkpoint")

    def test_new_dirty_clears_stale_retry_marker(self):
        """A new dirty event clears stale .compact-retry so the new cycle gets a fresh block."""
        with tempfile.TemporaryDirectory() as td:
            cwd = Path(td)
            env = {"CLAUDE_SESSION_ID": "s1"}
            run_cmd(["start", "Long Task"], cwd, env=env)
            task = list((cwd / ".carry" / "tasks").iterdir())[0]
            write_hook1 = {
                "session_id": "s1",
                "cwd": str(cwd),
                "tool_name": "Write",
                "tool_input": {"file_path": str(cwd / "a.txt")},
            }
            run_cmd(["hook-post-tool-use"], cwd, write_hook1)
            pc1 = run_cmd(["hook-pre-compact"], cwd, {"session_id": "s1", "cwd": str(cwd)})
            self.assertEqual(pc1.returncode, 2)
            self.assertTrue((task / ".compact-retry").exists(), "retry marker created after block")
            (task / ".dirty.json").unlink(missing_ok=True)
            write_hook2 = {
                "session_id": "s1",
                "cwd": str(cwd),
                "tool_name": "Write",
                "tool_input": {"file_path": str(cwd / "b.txt")},
            }
            run_cmd(["hook-post-tool-use"], cwd, write_hook2)
            self.assertFalse((task / ".compact-retry").exists(), "stale retry marker cleared by new dirty event")
            pc2 = run_cmd(["hook-pre-compact"], cwd, {"session_id": "s1", "cwd": str(cwd)})
            self.assertEqual(pc2.returncode, 2, "New dirty cycle must block PreCompact")

    def test_resume_index_contains_file_descriptions(self):
        """INDEX section in resume output must include updated descriptions for each file."""
        with tempfile.TemporaryDirectory() as td:
            cwd = Path(td)
            env = {"CLAUDE_SESSION_ID": "s1"}
            start = run_cmd(["start", "Index Desc Test"], cwd, env=env)
            self.assertEqual(start.returncode, 0, start.stderr)
            task_id = start.stdout.strip().split("\n")[0].split(": ")[-1].strip()
            result = run_cmd(["resume", task_id], cwd, env=env)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("=== carry-files INDEX ===", result.stdout)
            # Updated descriptions from v0.4.0
            self.assertIn("TASK.md  ← 目标、范围、验收标准、关键决策", result.stdout)
            self.assertIn("PROGRESS.md  ← 时间线工作记录、验证结果、Checkpoint Review", result.stdout)
            self.assertIn("FINDINGS.md  ← 已确认的知识、持久性待决问题、风险", result.stdout)
            self.assertIn("HANDOFF.md  ← 恢复要点（目标/位置/下一步/阻塞/待澄清项）", result.stdout)

    def test_resume_includes_guide_section(self):
        """Resume output must include CONTEXT PROTOCOL with navigation instructions."""
        with tempfile.TemporaryDirectory() as td:
            cwd = Path(td)
            env = {"CLAUDE_SESSION_ID": "s1"}
            start = run_cmd(["start", "Guide Test"], cwd, env=env)
            self.assertEqual(start.returncode, 0, start.stderr)
            task_id = start.stdout.strip().split("\n")[0].split(": ")[-1].strip()
            result = run_cmd(["resume", task_id], cwd, env=env)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("=== carry-files CONTEXT PROTOCOL ===", result.stdout)
            guide_part = result.stdout.split("=== carry-files CONTEXT PROTOCOL ===")[1]
            self.assertIn("TASK.md", guide_part)
            self.assertIn("PROGRESS.md", guide_part)
            self.assertIn("FINDINGS.md", guide_part)
            self.assertIn("MUST", guide_part)
            self.assertIn("DO NOT", guide_part)

    def test_session_start_compact_injects_descriptions(self):
        """SessionStart hook (source=compact) must inject INDEX with updated descriptions."""
        with tempfile.TemporaryDirectory() as td:
            cwd = Path(td)
            env = {"CLAUDE_SESSION_ID": "s1"}
            start = run_cmd(["start", "Compact Desc Test"], cwd, env=env)
            self.assertEqual(start.returncode, 0, start.stderr)
            hook_input = {
                "source": "compact",
                "session_id": "s1",
                "cwd": str(cwd),
            }
            result = run_cmd(["hook-session-start"], cwd, hook_input, env=env)
            self.assertEqual(result.returncode, 0, result.stderr)
            output = json.loads(result.stdout)
            context = output["hookSpecificOutput"]["additionalContext"]
            # Updated descriptions from v0.4.0
            self.assertIn("TASK.md  ← 目标、范围、验收标准、关键决策", context)
            self.assertIn("FINDINGS.md  ← 已确认的知识、持久性待决问题、风险", context)
            self.assertIn("HANDOFF.md  ← 恢复要点（目标/位置/下一步/阻塞/待澄清项）", context)

    def test_session_start_compact_injects_guide(self):
        """SessionStart hook (source=compact) must inject CONTEXT PROTOCOL."""
        with tempfile.TemporaryDirectory() as td:
            cwd = Path(td)
            env = {"CLAUDE_SESSION_ID": "s1"}
            start = run_cmd(["start", "Compact Guide Test"], cwd, env=env)
            self.assertEqual(start.returncode, 0, start.stderr)
            hook_input = {
                "source": "compact",
                "session_id": "s1",
                "cwd": str(cwd),
            }
            result = run_cmd(["hook-session-start"], cwd, hook_input, env=env)
            self.assertEqual(result.returncode, 0, result.stderr)
            output = json.loads(result.stdout)
            context = output["hookSpecificOutput"]["additionalContext"]
            self.assertIn("=== carry-files CONTEXT PROTOCOL ===", context)
            self.assertIn("DO NOT", context)

    # === v0.4.0 new tests ===

    def test_handoff_template_has_six_sections(self):
        """New HANDOFF template must contain all 6 structured sections."""
        with tempfile.TemporaryDirectory() as td:
            cwd = Path(td)
            env = {"CLAUDE_SESSION_ID": "s1"}
            run_cmd(["start", "Section Test"], cwd, env=env)
            task = list((cwd / ".carry" / "tasks").iterdir())[0]
            handoff = (task / "HANDOFF.md").read_text(encoding="utf-8")
            self.assertIn("## 目标与范围", handoff)
            self.assertIn("## 当前位置", handoff)
            self.assertIn("## 下一步行动", handoff)
            self.assertIn("## 阻塞与风险", handoff)
            self.assertIn("## 待澄清项", handoff)
            self.assertIn("## 文件索引", handoff)
            # Must contain ctx-ver marker
            self.assertIn("ctx-ver:2", handoff)

    def test_project_template_has_navigation_map(self):
        """New PROJECT.md template must contain 项目导航图 section."""
        with tempfile.TemporaryDirectory() as td:
            cwd = Path(td)
            run_cmd(["start", "Nav Map Test"], cwd)
            project = (cwd / ".carry" / "PROJECT.md").read_text(encoding="utf-8")
            self.assertIn("## 项目边界", project)
            self.assertIn("## 项目导航图", project)
            self.assertIn("## 稳定规则", project)
            self.assertIn("## 跨任务约束", project)

    def test_new_format_checkpoint_review_passes(self):
        """v0.4.0 new format Checkpoint Review (with quality self-check) must pass validation."""
        with tempfile.TemporaryDirectory() as td:
            cwd = Path(td)
            env = {"CLAUDE_SESSION_ID": "s1"}
            run_cmd(["start", "New Format Test"], cwd, env=env)
            task = list((cwd / ".carry" / "tasks").iterdir())[0]
            hook_input = {
                "session_id": "s1",
                "cwd": str(cwd),
                "tool_name": "Write",
                "tool_input": {"file_path": str(cwd / "x.txt")},
            }
            run_cmd(["hook-post-tool-use"], cwd, hook_input)
            write_checkpoint_review(task, REVIEW_BLOCK_NEW)
            checkpoint = run_cmd(["checkpoint"], cwd)
            self.assertEqual(checkpoint.returncode, 0, checkpoint.stdout + checkpoint.stderr)

    def test_old_format_checkpoint_review_still_passes(self):
        """Old format Checkpoint Review (6 file rows only) must still pass for backward compatibility."""
        with tempfile.TemporaryDirectory() as td:
            cwd = Path(td)
            env = {"CLAUDE_SESSION_ID": "s1"}
            run_cmd(["start", "Old Format Test"], cwd, env=env)
            task = list((cwd / ".carry" / "tasks").iterdir())[0]
            hook_input = {
                "session_id": "s1",
                "cwd": str(cwd),
                "tool_name": "Write",
                "tool_input": {"file_path": str(cwd / "x.txt")},
            }
            run_cmd(["hook-post-tool-use"], cwd, hook_input)
            write_checkpoint_review(task, REVIEW_BLOCK_OLD)
            checkpoint = run_cmd(["checkpoint"], cwd)
            self.assertEqual(checkpoint.returncode, 0, checkpoint.stdout + checkpoint.stderr)

    def test_ctx_meta_injected_on_checkpoint(self):
        """Checkpoint must inject ctx-meta comment into HANDOFF.md header."""
        with tempfile.TemporaryDirectory() as td:
            cwd = Path(td)
            env = {"CLAUDE_SESSION_ID": "s1"}
            run_cmd(["start", "Ctx Meta Test"], cwd, env=env)
            task = list((cwd / ".carry" / "tasks").iterdir())[0]
            # Verify ctx-ver is in initial template but not ctx-meta
            handoff_before = (task / "HANDOFF.md").read_text(encoding="utf-8")
            self.assertIn("ctx-ver:2", handoff_before)
            self.assertNotIn("ctx-meta:", handoff_before)
            # Dirty and checkpoint
            hook_input = {
                "session_id": "s1",
                "cwd": str(cwd),
                "tool_name": "Write",
                "tool_input": {"file_path": str(cwd / "x.txt")},
            }
            run_cmd(["hook-post-tool-use"], cwd, hook_input)
            write_checkpoint_review(task)
            checkpoint = run_cmd(["checkpoint"], cwd)
            self.assertEqual(checkpoint.returncode, 0, checkpoint.stdout + checkpoint.stderr)
            # Verify ctx-meta is now present
            handoff_after = (task / "HANDOFF.md").read_text(encoding="utf-8")
            self.assertIn("ctx-meta:", handoff_after)
            self.assertIn('"ver":2', handoff_after)
            self.assertIn('"budget":8192', handoff_after)
            self.assertIn('"bytes":', handoff_after)

    def test_new_format_rejects_missing_clarification_section(self):
        """New format with 上下文质量自检 but missing 待澄清项状态 must fail."""
        with tempfile.TemporaryDirectory() as td:
            cwd = Path(td)
            env = {"CLAUDE_SESSION_ID": "s1"}
            run_cmd(["start", "Missing Section Test"], cwd, env=env)
            task = list((cwd / ".carry" / "tasks").iterdir())[0]
            # New format with quality section but NO clarification tracking section
            bad_new_format = """## Checkpoint Review
### 文件更新状态
- PROJECT.md: no-change - unchanged
- STATE.md: no-change - unchanged
- TASK.md: no-change - unchanged
- FINDINGS.md: no-change - unchanged
- PROGRESS.md: updated - review recorded
- HANDOFF.md: updated - updated

### 上下文质量自检
- [x] HANDOFF 聚焦
- [x] 待澄清项已处理
- [x] 无上下文缺失
- [x] 无上下文泛滥
"""
            write_checkpoint_review(task, bad_new_format)
            hook_input = {
                "session_id": "s1",
                "cwd": str(cwd),
                "tool_name": "Write",
                "tool_input": {"file_path": str(cwd / "x.txt")},
            }
            run_cmd(["hook-post-tool-use"], cwd, hook_input)
            checkpoint = run_cmd(["checkpoint"], cwd)
            self.assertNotEqual(checkpoint.returncode, 0)
            self.assertIn("待澄清项状态", checkpoint.stdout)

    def test_guide_includes_clarification_navigation(self):
        """GUIDE section must mention 待澄清项 and FINDINGS.md relationship."""
        with tempfile.TemporaryDirectory() as td:
            cwd = Path(td)
            env = {"CLAUDE_SESSION_ID": "s1"}
            start = run_cmd(["start", "Clar Nav Test"], cwd, env=env)
            self.assertEqual(start.returncode, 0, start.stderr)
            # GUIDE is printed during start
            self.assertIn("待澄清项", start.stdout)
            self.assertIn("FINDINGS.md", start.stdout)


if __name__ == "__main__":
    unittest.main()
