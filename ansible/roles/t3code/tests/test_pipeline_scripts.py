"""Offline checks for t3-check and t3-evidence, with stand-ins for the tools they call."""

import os
from pathlib import Path
import subprocess
import tempfile
import unittest

FILES = Path(__file__).resolve().parents[1] / "files"
TOOLS = ("pnpm", "go", "gremlins", "t3-sonar")


class PipelineScripts(unittest.TestCase):
    def setUp(self):
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.calls = folder / "calls"
        self.tools = folder / "bin"
        self.tools.mkdir()
        for tool in TOOLS:
            self.stub(tool, 0)
        self.remote = folder / "remote.git"
        self.repo = folder / "repo"
        self.env = {
            **os.environ,
            "HOME": str(folder),
            "PATH": f"{self.tools}:{os.environ['PATH']}",
            "GIT_CONFIG_COUNT": "2",
            "GIT_CONFIG_KEY_0": "user.name", "GIT_CONFIG_VALUE_0": "Test",
            "GIT_CONFIG_KEY_1": "user.email", "GIT_CONFIG_VALUE_1": "test@example.com",
        }
        subprocess.run(["git", "init", "-q", "--bare", self.remote], check=True)
        subprocess.run(["git", "init", "-q", "-b", "main", self.repo], check=True)
        for path in ("cube", "workers", ".pipeline/evidence"):
            (self.repo / path).mkdir(parents=True)
        (self.repo / "cube/package.json").write_text('{"scripts": {"test:mutation": "x"}}')
        (self.repo / "workers/go.mod").write_text("module x\n")
        (self.repo / ".git/info/exclude").write_text(".pipeline/\n")
        self.git("add", ".")
        self.git("commit", "-qm", "base")
        self.git("remote", "add", "origin", str(self.remote))
        self.git("push", "-q", "origin", "main")

    def stub(self, tool, code, when=""):
        condition = f'case "$*" in *"{when}"*) exit {code} ;; esac'
        script = f'#!/bin/bash\necho "{tool} $*" >> {self.calls}\necho "{tool} output"\n{condition}\n'
        (self.tools / tool).write_text(script)
        (self.tools / tool).chmod(0o755)

    def git(self, *args):
        result = subprocess.run(["git", *args], cwd=self.repo, env=self.env, check=True,
                                capture_output=True, text=True)
        return result.stdout.strip()

    def run_script(self, name, *args, cwd="."):
        return subprocess.run([FILES / name, *args], cwd=self.repo / cwd, env=self.env,
                              capture_output=True, text=True)

    def test_check_passes_from_a_subfolder_without_running_the_gates(self):
        result = self.run_script("t3-check", cwd="cube")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("sonar", self.calls.read_text())
        self.assertNotIn("mutation", self.calls.read_text())

    def test_check_reports_a_failure_and_still_runs_the_rest(self):
        self.stub("pnpm", 1, when="lint")
        result = self.run_script("t3-check")
        self.assertEqual(result.returncode, 1)
        self.assertIn("FAIL  app-lint", result.stdout)
        self.assertIn("ok    workers-tests", result.stdout)
        self.assertNotIn("All checks passed", result.stdout)

    def test_push_check_runs_both_gates(self):
        result = self.run_script("t3-check", "--push", "origin/main")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        calls = self.calls.read_text()
        self.assertIn("pnpm test:mutation", calls)
        self.assertIn("gremlins unleash", calls)
        self.assertIn("t3-sonar check origin/main --lcov", calls)

    def test_push_check_skips_the_gates_after_a_failure(self):
        self.stub("go", 1, when="test")
        result = self.run_script("t3-check", "--push", "origin/main")
        self.assertEqual(result.returncode, 1)
        self.assertNotIn("t3-sonar", self.calls.read_text())

    def test_push_check_fails_when_sonar_fails(self):
        self.stub("t3-sonar", 1)
        result = self.run_script("t3-check", "--push", "origin/main")
        self.assertEqual(result.returncode, 1)
        self.assertIn("FAIL  sonar", result.stdout)

    def test_gremlins_without_eligible_files_passes_and_other_codes_fail(self):
        for code, expected in ((20, 0), (10, 1)):
            with self.subTest(code=code):
                self.stub("gremlins", code)
                result = self.run_script("t3-check", "--push", "origin/main")
                self.assertEqual(result.returncode, expected, result.stdout)

    def test_push_check_refuses_uncommitted_changes(self):
        (self.repo / "cube/new.ts").write_text("x")
        result = self.run_script("t3-check", "--push", "origin/main")
        self.assertEqual(result.returncode, 1)
        self.assertFalse(self.calls.exists())

    def test_check_rejects_unknown_arguments(self):
        for args in (["--push"], ["--push", "main"], ["now"]):
            with self.subTest(args=args):
                self.assertEqual(self.run_script("t3-check", *args).returncode, 64)

    def test_evidence_publishes_only_screenshots_without_touching_the_branch(self):
        (self.repo / ".pipeline/evidence/1-create.png").write_bytes(b"one")
        (self.repo / ".pipeline/evidence/notes.txt").write_text("private")
        head = self.git("rev-parse", "HEAD")
        result = self.run_script("t3-evidence", "my-task")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.git("fetch", "-q", "origin", "pipeline-evidence/my-task")
        self.assertEqual(self.git("ls-tree", "--name-only", "FETCH_HEAD"), "1-create.png")
        commit = self.git("rev-parse", "FETCH_HEAD")
        self.assertIn(f"/blob/{commit}/1-create.png?raw=true)", result.stdout)
        self.assertEqual(self.git("rev-parse", "HEAD"), head)
        self.assertEqual(self.git("status", "--porcelain"), "")

    def test_evidence_can_be_replaced_without_a_force_push(self):
        screenshot = self.repo / ".pipeline/evidence/1-create.png"
        for content in (b"one", b"two"):
            screenshot.write_bytes(content)
            self.assertEqual(self.run_script("t3-evidence", "my-task").returncode, 0)
        self.git("fetch", "-q", "origin", "pipeline-evidence/my-task")
        self.assertEqual(self.git("show", "FETCH_HEAD:1-create.png"), "two")
        self.assertEqual(self.git("rev-list", "--count", "FETCH_HEAD"), "2")

    def test_evidence_works_in_a_linked_worktree(self):
        self.git("worktree", "add", "-q", "-b", "agent/x", "../linked")
        folder = self.repo.parent / "linked/.pipeline/evidence"
        folder.mkdir(parents=True)
        (folder / "1.png").write_bytes(b"one")
        result = self.run_script("t3-evidence", "x", cwd="../linked")
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_evidence_fails_without_screenshots_or_with_a_bad_slug(self):
        self.assertEqual(self.run_script("t3-evidence", "my-task").returncode, 1)
        self.assertEqual(self.run_script("t3-evidence", "../x").returncode, 64)


if __name__ == "__main__":
    unittest.main()
