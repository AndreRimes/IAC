"""Offline regression checks for the Cube PR gates and Git pre-push hook."""

import argparse
from contextlib import chdir, redirect_stdout
import importlib.util
import io
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

FILES = Path(__file__).resolve().parents[1] / "files"
spec = importlib.util.spec_from_file_location("sonar", FILES / "t3-sonar.py")
sonar = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sonar)


class CubeGate(unittest.TestCase):
    def setUp(self):
        self.enterContext(chdir(self.enterContext(tempfile.TemporaryDirectory())))
        self.enterContext(redirect_stdout(io.StringIO()))
        sonar.git("init", "-q", "-b", "main")
        Path("sonar-project.properties").write_text(f"sonar.projectKey={sonar.CUBE}\n")
        sonar.git("add", ".")
        self.commit("stale local main")
        sonar.git("switch", "-qc", "agent/test")
        for folder in ("cube", "workers"):
            Path(folder).mkdir()
        Path(sonar.STRYKER).write_text("export default {}\n")
        sonar.git("add", ".")
        self.commit("base")
        sonar.git("update-ref", "refs/remotes/origin/main", "HEAD")
        self.target = sonar.git("rev-parse", "HEAD")
        self.commit("head")
        self.status = "OK"
        self.issues = []
        self.hotspots = []
        self.warnings = []
        self.scans = []
        self.task_override = {}
        self.mutation_runs = []
        self.mutation_codes = {"pnpm": 0, "gremlins": 0}
        self.enterContext(patch.object(sonar, "api", self.api))
        self.enterContext(patch.object(sonar, "token", return_value="test"))
        self.real_run = subprocess.run
        self.enterContext(patch.object(subprocess, "run", self.run_scanner))

    def commit(self, message):
        sonar.git("-c", "user.name=Test", "-c", "user.email=test@example.com",
                  "commit", "--allow-empty", "-qm", message)

    def run_scanner(self, cmd, **kwargs):
        if cmd[0] in self.mutation_codes:
            self.mutation_runs.append((cmd, kwargs["cwd"].name, kwargs["env"]["MUTATION_BASE"]))
            return subprocess.CompletedProcess(cmd, self.mutation_codes[cmd[0]])
        if cmd[0] != "sonar-scanner":
            return self.real_run(cmd, **kwargs)
        folder = kwargs["cwd"]
        self.assertEqual(sonar.git("rev-parse", "HEAD", cwd=folder), sonar.git("rev-parse", "HEAD"))
        for ref in ("main", "origin/main"):
            self.assertEqual(sonar.git("rev-parse", ref, cwd=folder), self.target)
        self.assertFalse((folder / "lcov.info").exists())
        props = dict(arg.removeprefix("-Dsonar.").split("=", 1) for arg in cmd[1:])
        self.scans.append(props)
        self.assertEqual(props["projectKey"], sonar.CUBE)
        self.assertEqual(props["pullrequest.branch"], sonar.git("branch", "--show-current"))
        self.assertEqual(props["pullrequest.base"], "main")
        self.assertEqual(props["scm.revision"], sonar.git("rev-parse", "HEAD"))
        self.assertNotIn("scm.disabled", props)
        self.pr = props["pullrequest.key"]
        self.assertTrue(self.pr.startswith("t3-"))
        (folder / ".scannerwork").mkdir()
        (folder / ".scannerwork/report-task.txt").write_text("ceTaskId=task\n")

    def api(self, endpoint, **params):
        if endpoint == "qualitygates/get_by_project":
            return {"qualityGate": {"name": "Cube"}}
        if endpoint == "project_analyses/search":
            self.assertEqual(params, dict(project=sonar.CUBE, branch="main", ps=1))
            return {"analyses": [{"revision": self.target}]}
        if endpoint == "ce/task":
            self.assertEqual(params["id"], "task")
            return {"task": {"status": "SUCCESS", "analysisId": "analysis", "componentKey": sonar.CUBE,
                             "pullRequest": self.pr, "warnings": self.warnings,
                             "warningCount": len(self.warnings), **self.task_override}}
        if endpoint == "qualitygates/project_status":
            self.assertEqual(params, {"analysisId": "analysis"})
            return {"projectStatus": {"status": self.status, "conditions": []}}
        if endpoint in ("issues/search", "hotspots/search"):
            self.assertEqual(params["pullRequest"], self.pr)
            kind = endpoint.split("/")[0]
            self.assertEqual(params["components" if kind == "issues" else "project"], sonar.CUBE)
            keys = self.issues if kind == "issues" else self.hotspots
            return {"paging": {"total": len(keys)}, kind: [
                {"key": k, "component": sonar.CUBE + ":file", "severity": "MINOR",
                 "rule": "ts:rule", "message": "warning"} for k in keys]}
        self.fail(endpoint)

    def check(self, lcov=None, go_cover=None):
        return sonar.check(argparse.Namespace(base="origin/main", lcov=lcov, go_cover=go_cover))

    def mutation(self):
        return sonar.mutation(argparse.Namespace(base="origin/main"))

    def push_allowed(self, branch="agent/test"):
        commit = sonar.git("rev-parse", "HEAD")
        line = f"HEAD {commit} refs/heads/{branch} {'0' * 40}\n"
        return subprocess.run(["sh", FILES / "t3-sonar-pre-push"], input=line, text=True,
                              capture_output=True).returncode == 0

    def test_first_push_scans_only_committed_head_and_passes_reports(self):
        self.assertFalse(self.push_allowed())
        lcov, go = Path("lcov.info"), Path("go.cover")
        lcov.touch()
        go.touch()
        self.assertEqual(self.check(lcov, go), 0)
        self.assertEqual(len(self.scans), 1)
        self.assertEqual(self.scans[0]["javascript.lcov.reportPaths"], str(lcov.resolve()))
        self.assertEqual(self.scans[0]["go.coverage.reportPaths"], str(go.resolve()))
        self.assertFalse(self.push_allowed())
        lcov.unlink()
        go.unlink()
        self.assertEqual(self.mutation(), 0)
        self.assertTrue(self.push_allowed())
        self.assertFalse(self.push_allowed("agent/other"))
        self.commit("adjustment")
        self.assertFalse(self.push_allowed())

    def test_branch_keys_are_stable_and_isolated(self):
        self.check()
        first = self.pr
        self.commit("adjustment")
        self.check()
        self.assertEqual(self.pr, first)
        sonar.git("switch", "-qc", "agent/other")
        self.check()
        self.assertNotEqual(self.pr, first)

    def test_base_advance_invalidates_pass(self):
        self.assertEqual(self.check(), 0)
        sonar.git("update-ref", "refs/remotes/origin/main", "HEAD")
        self.assertFalse(self.push_allowed())
        with self.assertRaisesRegex(RuntimeError, "finish analyzing"):
            self.check()
        self.assertEqual(len(self.scans), 1)

    def test_changed_scanner_settings_rejected_before_upload(self):
        Path("sonar-project.properties").write_text("sonar.projectKey=other\n")
        sonar.git("add", "sonar-project.properties")
        self.commit("change scope")
        with self.assertRaisesRegex(RuntimeError, "configuration changed"):
            self.check()
        self.assertFalse(self.scans)
        self.assertFalse(self.push_allowed())

    def test_old_receipt_cannot_authorize_an_agent_push(self):
        head = sonar.git("rev-parse", "HEAD")
        Path(".git/t3-sonar-pass").write_text(f"{head} {self.target} refs/remotes/origin/main\n")
        self.assertFalse(self.push_allowed())
        self.assertTrue(self.push_allowed("unmanaged"))

    def test_new_issue_hotspot_or_warning_blocks_green_gate(self):
        for field in ("issues", "hotspots", "warnings"):
            with self.subTest(field=field), patch.object(self, field, ["new"]):
                self.assertEqual(self.check(), 1)
                self.assertFalse(self.push_allowed())

    def test_red_or_missing_gate_revokes_previous_pass(self):
        for status in ("ERROR", "NONE"):
            self.status = "OK"
            self.assertEqual(self.check(), 0)
            self.status = status
            self.assertEqual(self.check(), 1)
            self.assertFalse(self.push_allowed())

    def test_unverified_analysis_never_passes(self):
        for override in ({"componentKey": "other"}, {"pullRequest": None}, {"analysisId": ""},
                         {"pullRequest": "21"}, {"warningCount": 1}, {"status": "FAILED"}):
            with self.subTest(override=override):
                self.task_override = override
                with self.assertRaises(RuntimeError):
                    self.check()
                self.assertFalse(self.push_allowed())

    def test_scanner_failure_revokes_pass(self):
        self.assertEqual(self.check(), 0)
        with patch.object(sonar, "scan", side_effect=TimeoutError):
            with self.assertRaises(TimeoutError):
                self.check()
        self.assertFalse(self.push_allowed())

    def test_mutation_runs_both_tools_on_the_merge_base(self):
        self.assertEqual(self.mutation(), 0)
        self.assertEqual([(cmd[0], cwd, base) for cmd, cwd, base in self.mutation_runs],
                         [("pnpm", "cube", self.target), ("gremlins", "workers", self.target)])
        self.assertIn(self.target, self.mutation_runs[1][0])

    def test_surviving_mutants_revoke_previous_pass(self):
        for tool, code in (("pnpm", 1), ("gremlins", 10)):
            with self.subTest(tool=tool):
                self.assertEqual(self.check(), 0)
                self.assertEqual(self.mutation(), 0)
                self.assertTrue(self.push_allowed())
                with patch.dict(self.mutation_codes, {tool: code}):
                    self.assertEqual(self.mutation(), 1)
                self.assertFalse(self.push_allowed())

    def test_no_eligible_go_file_passes(self):
        self.mutation_codes["gremlins"] = sonar.GREMLINS_NO_ELIGIBLE_FILE
        self.assertEqual(self.mutation(), 0)

    def test_uncommitted_changes_or_changed_scope_rejected_before_running(self):
        Path("cube/new.ts").touch()
        with self.assertRaisesRegex(RuntimeError, "Commit every change"):
            self.mutation()
        Path("cube/new.ts").unlink()
        Path(sonar.STRYKER).write_text("export default { thresholds: {} }\n")
        sonar.git("add", ".")
        self.commit("weaken threshold")
        with self.assertRaisesRegex(RuntimeError, "configuration changed"):
            self.mutation()
        self.assertFalse(self.mutation_runs)

    def test_base_without_mutation_gate_passes_without_running(self):
        sonar.git("update-ref", "refs/remotes/origin/main", "main")
        self.assertEqual(self.mutation(), 0)
        self.assertFalse(self.mutation_runs)
