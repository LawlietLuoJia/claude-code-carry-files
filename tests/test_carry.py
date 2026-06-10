import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills" / "carry-files" / "scripts" / "carry.py"
REVIEW_BLOCK = """## Checkpoint Review
- PROJECT.md: no-change - project-level context unchanged
- STATE.md: no-change - project-level state unchanged
- TASK.md: no-change - task definition unchanged
- FINDINGS.md: no-change - no new stable findings
- PROGRESS.md: updated - checkpoint review recorded
- HANDOFF.md: updated - handoff remains continuation-ready
"""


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
            self.assertEqual(next_handoff, original_handoff)
            self.assertNotIn("Recent Checkpoint", next_handoff)

    def test_precompact_deadlock_protection(self):
        """PreCompact allows compaction on 2nd attempt if still dirty (deadlock protection)."""
        with tempfile.TemporaryDirectory() as td:
            cwd = Path(td)
            env = {"CLAUDE_SESSION_ID": "s1"}
            run_cmd(["start", "Long Task"], cwd, env=env)
            # Make task dirty
            write_hook = {
                "session_id": "s1",
                "cwd": str(cwd),
                "tool_name": "Write",
                "tool_input": {"file_path": str(cwd / "x.txt")},
            }
            run_cmd(["hook-post-tool-use"], cwd, write_hook)
            # First PreCompact: should block (exit 2)
            first = run_cmd(["hook-pre-compact"], cwd, {"session_id": "s1", "cwd": str(cwd)})
            self.assertEqual(first.returncode, 2)
            # Second PreCompact: should allow (deadlock protection)
            second = run_cmd(["hook-pre-compact"], cwd, {"session_id": "s1", "cwd": str(cwd)})
            self.assertEqual(second.returncode, 0)

    def test_checkpoint_clears_retry_then_dirty_blocks_again(self):
        """After checkpoint clears .compact-retry, a new dirty cycle must block PreCompact again."""
        with tempfile.TemporaryDirectory() as td:
            cwd = Path(td)
            env = {"CLAUDE_SESSION_ID": "s1"}
            run_cmd(["start", "Long Task"], cwd, env=env)
            # Make task dirty → PreCompact blocks
            write_hook = {
                "session_id": "s1",
                "cwd": str(cwd),
                "tool_name": "Write",
                "tool_input": {"file_path": str(cwd / "x.txt")},
            }
            run_cmd(["hook-post-tool-use"], cwd, write_hook)
            block1 = run_cmd(["hook-pre-compact"], cwd, {"session_id": "s1", "cwd": str(cwd)})
            self.assertEqual(block1.returncode, 2, "First dirty cycle must block PreCompact")
            # Checkpoint cleans up .dirty.json AND .compact-retry
            task_dirs = list((cwd / ".carry" / "tasks").iterdir())
            write_checkpoint_review(task_dirs[0])
            checkpoint = run_cmd(["checkpoint"], cwd)
            self.assertEqual(checkpoint.returncode, 0, checkpoint.stderr)
            # Verify .compact-retry is gone
            retry_marker = task_dirs[0] / ".compact-retry"
            self.assertFalse(retry_marker.exists(), ".compact-retry must be removed by checkpoint")
            # New dirty event (second cycle)
            write_hook2 = {
                "session_id": "s1",
                "cwd": str(cwd),
                "tool_name": "Write",
                "tool_input": {"file_path": str(cwd / "y.txt")},
            }
            run_cmd(["hook-post-tool-use"], cwd, write_hook2)
            # PreCompact must block again (no stale retry marker)
            block2 = run_cmd(["hook-pre-compact"], cwd, {"session_id": "s1", "cwd": str(cwd)})
            self.assertEqual(block2.returncode, 2, "Second dirty cycle must also block PreCompact")

    def test_checkpoint_failure_keeps_dirty(self):
        """Checkpoint failure preserves .dirty.json so Stop keeps blocking and PreCompact blocks once per retry cycle."""
        with tempfile.TemporaryDirectory() as td:
            cwd = Path(td)
            env = {"CLAUDE_SESSION_ID": "s1"}
            run_cmd(["start", "Long Task"], cwd, env=env)
            task = list((cwd / ".carry" / "tasks").iterdir())[0]
            # Make task dirty
            write_hook = {
                "session_id": "s1",
                "cwd": str(cwd),
                "tool_name": "Write",
                "tool_input": {"file_path": str(cwd / "x.txt")},
            }
            run_cmd(["hook-post-tool-use"], cwd, write_hook)
            # Make HANDOFF oversized to force checkpoint failure before marker cleanup
            (task / "HANDOFF.md").write_text("x" * 9000, encoding="utf-8")
            # Checkpoint should fail and NOT clean markers
            result = run_cmd(["checkpoint"], cwd)
            self.assertNotEqual(result.returncode, 0, "Checkpoint must fail on oversized HANDOFF")
            # .dirty.json must still exist
            self.assertTrue((task / ".dirty.json").exists(), ".dirty.json must survive failed checkpoint")
            # Stop must still block
            stop = run_cmd(["hook-stop"], cwd, {"session_id": "s1", "cwd": str(cwd)})
            self.assertEqual(stop.returncode, 2, "Stop must still block after failed checkpoint")
            # PreCompact must still block
            pc = run_cmd(["hook-pre-compact"], cwd, {"session_id": "s1", "cwd": str(cwd)})
            self.assertEqual(pc.returncode, 2, "PreCompact must still block after failed checkpoint")

    def test_new_dirty_clears_stale_retry_marker(self):
        """A new dirty event clears stale .compact-retry so the new cycle gets a fresh block."""
        with tempfile.TemporaryDirectory() as td:
            cwd = Path(td)
            env = {"CLAUDE_SESSION_ID": "s1"}
            run_cmd(["start", "Long Task"], cwd, env=env)
            task = list((cwd / ".carry" / "tasks").iterdir())[0]
            # First dirty cycle → PreCompact blocks and creates .compact-retry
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
            # Simulate: user runs checkpoint, which clears .dirty.json but retry marker
            # somehow survives (defensive test). Manually remove .dirty to simulate
            # a partially-cleaned state with stale retry marker.
            (task / ".dirty.json").unlink(missing_ok=True)
            # New dirty event should clear the stale retry marker
            write_hook2 = {
                "session_id": "s1",
                "cwd": str(cwd),
                "tool_name": "Write",
                "tool_input": {"file_path": str(cwd / "b.txt")},
            }
            run_cmd(["hook-post-tool-use"], cwd, write_hook2)
            self.assertFalse((task / ".compact-retry").exists(), "stale retry marker cleared by new dirty event")
            # PreCompact should block (fresh cycle, no stale marker)
            pc2 = run_cmd(["hook-pre-compact"], cwd, {"session_id": "s1", "cwd": str(cwd)})
            self.assertEqual(pc2.returncode, 2, "New dirty cycle must block PreCompact")


    def test_resume_index_contains_file_descriptions(self):
        """INDEX section in resume output must include ← descriptions for each file."""
        with tempfile.TemporaryDirectory() as td:
            cwd = Path(td)
            env = {"CLAUDE_SESSION_ID": "s1"}
            start = run_cmd(["start", "Index Desc Test"], cwd, env=env)
            self.assertEqual(start.returncode, 0, start.stderr)
            # Extract task_id from first line of start output (e.g. "carry-files task created: 2026-06-10-index-desc-test")
            task_id = start.stdout.strip().split("\n")[0].split(": ")[-1].strip()
            result = run_cmd(["resume", task_id], cwd, env=env)
            self.assertEqual(result.returncode, 0, result.stderr)
            # Must contain the INDEX header
            self.assertIn("=== carry-files INDEX ===", result.stdout)
            # Must contain ← separator for each file
            self.assertIn("TASK.md  ← 目标、范围、验收标准、关键决策", result.stdout)
            self.assertIn("PROGRESS.md  ← 时间线工作记录、验证结果、Checkpoint Review", result.stdout)
            self.assertIn("FINDINGS.md  ← 稳定发现、失败教训、开放问题、风险", result.stdout)
            self.assertIn("HANDOFF.md  ← 恢复要点（当前状态/下一步/阻塞项）", result.stdout)

    def test_resume_includes_guide_section(self):
        """Resume output must include GUIDE section with navigation instructions."""
        with tempfile.TemporaryDirectory() as td:
            cwd = Path(td)
            env = {"CLAUDE_SESSION_ID": "s1"}
            start = run_cmd(["start", "Guide Test"], cwd, env=env)
            self.assertEqual(start.returncode, 0, start.stderr)
            task_id = start.stdout.strip().split("\n")[0].split(": ")[-1].strip()
            result = run_cmd(["resume", task_id], cwd, env=env)
            self.assertEqual(result.returncode, 0, result.stderr)
            # Must contain GUIDE header
            self.assertIn("=== carry-files GUIDE ===", result.stdout)
            # Must contain navigation keywords
            self.assertIn("TASK.md", result.stdout.split("=== carry-files GUIDE ===")[1])
            self.assertIn("PROGRESS.md", result.stdout.split("=== carry-files GUIDE ===")[1])
            self.assertIn("FINDINGS.md", result.stdout.split("=== carry-files GUIDE ===")[1])

    def test_session_start_compact_injects_descriptions(self):
        """SessionStart hook (source=compact) must inject INDEX with descriptions."""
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
            # Parse the JSON output
            output = json.loads(result.stdout)
            context = output["hookSpecificOutput"]["additionalContext"]
            # Must contain descriptions in the injected context
            self.assertIn("TASK.md  ← 目标、范围、验收标准、关键决策", context)
            self.assertIn("FINDINGS.md  ← 稳定发现、失败教训、开放问题、风险", context)
            self.assertIn("HANDOFF.md  ← 恢复要点（当前状态/下一步/阻塞项）", context)

    def test_session_start_compact_injects_guide(self):
        """SessionStart hook (source=compact) must inject GUIDE section."""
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
            self.assertIn("=== carry-files GUIDE ===", context)
            self.assertIn("优先提供文档路径链接", context)


if __name__ == "__main__":
    unittest.main()
