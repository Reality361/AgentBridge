"""End-to-end tests with isolated local Git repositories."""

import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SOURCE = Path(__file__).resolve().parents[1]


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="agentbridge-test-")
        self.addCleanup(temporary.cleanup)
        self.repo = Path(temporary.name) / "项目 演示 [a]&b"
        self.repo.mkdir()
        self.handoff = self.repo / "HANDOFF.md"
        self.env = os.environ.copy()
        self.env["GIT_CONFIG_NOSYSTEM"] = "1"
        self.env["GIT_CONFIG_GLOBAL"] = os.devnull
        self.git("init", "--quiet", "--initial-branch=main")
        self.git("config", "user.name", "AgentBridge Test")
        self.git("config", "user.email", "test@example.invalid")
        self.git("config", "core.autocrlf", "false")
        self.git("config", "commit.gpgsign", "false")

    def git(self, *args):
        return subprocess.run(
            ["git", "-C", str(self.repo), *args], env=self.env,
            capture_output=True, check=True,
        ).stdout

    def cli(self, *args, code=0):
        result = subprocess.run(
            [sys.executable, "-B", "-m", "agentbridge", "--repo", str(self.repo), *args],
            cwd=SOURCE, env=self.env, encoding="utf-8", capture_output=True, check=False,
        )
        self.assertEqual(result.returncode, code, result.stderr)
        return result

    def seed(self):
        tracked = self.repo / "中文 [记录] & demo.txt"
        tracked.write_bytes(b"baseline\n")
        self.git("add", "--", tracked.name)
        self.git("commit", "--quiet", "-m", "baseline")
        return tracked

    def test_workflow_and_same_status_content_change(self):
        tracked = self.seed()
        tracked.write_bytes(b"staged content\n")
        self.git("add", "--", tracked.name)
        tracked.write_bytes(b"working secret body\n")
        (self.repo / "新文件.txt").touch()
        notes_dir = self.repo / ".agentbridge"
        notes_dir.mkdir()
        notes = notes_dir / "context.toml"
        notes.write_text('task = "继续导出"\ntests = "已有记录：2 项通过。"\n', encoding="utf-8")

        preview = self.cli("handoff", "--target", "codex").stdout
        self.assertFalse(self.handoff.exists())
        self.assertIn(tracked.name, preview)
        self.assertIn("[MM]", preview)
        self.assertIn("新文件.txt", preview)
        self.assertIn("继续导出", preview)
        self.assertIn("已有记录：2 项通过", preview)
        self.assertIn("> 未知", preview)
        self.assertNotIn("working secret body", preview)

        self.cli("handoff", "--target", "codex", "--apply")
        before = self.handoff.read_bytes()
        self.cli("verify")
        self.assertIn("Codex", self.cli("resume").stdout)
        self.cli("handoff", "--target", "claude", "--apply", code=2)
        self.assertEqual(before, self.handoff.read_bytes())

        tracked.write_bytes(b"changed but still MM\n")
        self.assertIn("工作区 Diff", self.cli("verify", code=1).stderr)
        self.cli("resume", code=1)
        tracked.write_bytes(b"working secret body\n")
        self.cli("verify")

        self.cli("undo")
        self.assertEqual(before, self.handoff.read_bytes())
        self.cli("undo", "--apply")
        self.assertFalse(self.handoff.exists())
        archive, = notes_dir.glob("undo-*/HANDOFF.md")
        self.assertEqual(before, archive.read_bytes())
        archive.rename(self.handoff)
        self.cli("verify")

    def test_unborn_head_and_staged_binary(self):
        binary = self.repo / "新 文件.bin"
        binary.write_bytes(b"\0binary data")
        self.git("add", "--", binary.name)
        snapshot = self.cli("snapshot").stdout
        self.assertIn("未知（没有提交）", snapshot)
        self.assertIn("二进制变更 1 个", snapshot)
        self.cli("handoff", "--target", "claude", "--apply")
        self.assertIn("Claude Code", self.cli("resume").stdout)
        self.git("commit", "--quiet", "-m", "first commit")
        self.assertIn("HEAD", self.cli("verify", code=1).stderr)

    def test_renames_and_untracked_status(self):
        tracked = self.seed()
        renamed = self.repo / "改名 & [ok].txt"
        self.git("mv", "--", tracked.name, renamed.name)
        preview = self.cli("snapshot").stdout
        self.assertIn(f'"{tracked.name}" → "{renamed.name}"', preview)
        self.cli("handoff", "--apply")
        (self.repo / "later.txt").touch()
        self.assertIn("文件状态或路径", self.cli("verify", code=1).stderr)

    def test_refuses_outside_or_malformed_context(self):
        self.seed()
        self.cli("handoff", "--context", "../external.toml", "--apply", code=2)
        notes = self.repo / "notes [测试].toml"
        notes.write_text("tests = ['test']", encoding="utf-8")
        self.cli("handoff", "--context", notes.name, "--apply", code=2)
        notes.write_text('task = "继续"', encoding="utf-8")
        self.assertIn("继续", self.cli("snapshot", "--context", notes.name).stdout)
        self.assertFalse(self.handoff.exists())

    def test_preserves_existing_user_document(self):
        self.seed()
        self.handoff.write_bytes(b"# User notes\n")
        self.cli("handoff", "--apply", code=2)
        self.cli("undo", "--apply", code=2)
        self.cli("resume", code=2)
        self.assertEqual(self.handoff.read_bytes(), b"# User notes\n")
